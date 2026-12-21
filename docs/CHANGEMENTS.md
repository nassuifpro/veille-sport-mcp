# Changements et difficultés rencontrées

Ce fichier recense les problèmes rencontrés en faisant tourner le projet de bout en bout sous Windows 11, et les corrections apportées. Les noms des tables et des outils MCP n'ont pas changé.

## Environnement

1. **`python` introuvable dans le PATH.** Sous Windows, la commande `python` renvoie vers le raccourci du Microsoft Store. Python 3.13 est bien installé, mais seulement accessible par le lanceur `py`. Le venv a donc été créé avec `py -3.13 -m venv .venv`, puis toutes les commandes passent par `.venv\Scripts\python.exe`, ou par `python` une fois le venv activé.
2. **Disque C: plein.** Il restait 10 Mo libres, et `pip install` échouait avec `OSError: [Errno 28] No space left on device`. Les caches pip et npm et le dossier Temp de l'utilisateur ont été vidés, ce qui a libéré environ 2,3 Go. L'installation a ensuite été relancée avec `--no-cache-dir`. Plus tard, pour tenter d'installer n8n, le dossier `.cache\codex-runtimes` (2,2 Go) a aussi été supprimé (voir point 6).
3. **Versions installées.** fastmcp 4.2.10, httpx2 2.18.1, mcp 2.3.0, SQLAlchemy 2.1.10, psycopg 3.3.10. Les imports du code (`import httpx2`, `fastmcp.server.providers.openapi`) correspondent à ces versions et n'ont pas eu besoin d'être modifiés.
4. **Connexion PostgreSQL refusée.** Dans `.env`, `DATABASE_URL` contenait encore le texte d'exemple `MOT_DE_PASSE` repris de `.env.example`. La connexion échouait avec « authentification par mot de passe échouée pour l'utilisateur postgres ». Une fois le mot de passe renseigné, la base `veille_sport` n'existait pas encore. Elle a été créée par script (`CREATE DATABASE veille_sport`), puis les tables ont été créées par `init_db()`.
5. **Encodage sous PowerShell 5.1.** `Get-Content` puis `Set-Content` lisent un fichier UTF-8 sans BOM comme de l'ANSI (cp1252), ce qui a abîmé les accents de `db.py` (« ModÃ¨le » au lieu de « Modèle »). Le fichier a été réparé, et les fichiers sont désormais écrits explicitement en UTF-8. Les scripts Python sont lancés avec `PYTHONIOENCODING=utf-8` pour que les accents s'affichent correctement dans la console.
6. **n8n impossible à installer en local, faute de place disque.**
   - `npx n8n` a d'abord téléchargé environ 0,85 Go de paquets, puis s'est arrêté avec `npm error code ECOMPROMISED – Lock compromised` : le verrou de npx a expiré parce que l'installation de n8n 2.50.16 (des milliers de dépendances) était trop longue.
   - Deuxième essai avec `npm install -g n8n` (sans npx), après avoir libéré 2,2 Go : l'installation a rempli le disque jusqu'à 0 octet libre. n8n installé dépasse 3 Go une fois ses dépendances extraites (LangChain, pilotes de bases, etc.). L'installation partielle a été supprimée.
   - **Décision :** l'implémentation partielle étant acceptée, l'agent n8n est livré sous forme de workflow importable (`n8n_workflow.json`), mais n'a pas été exécuté sur cette machine. La faisabilité de la chaîne OpenAlex → base → serveur MCP → outils est démontrée par `test_mcp.py`, un client MCP qui joue le rôle de l'agent : il découvre les outils puis les appelle.
   - Pour exécuter l'agent, il faut environ 4 Go libres, puis `npm install -g n8n` et `n8n`, ou bien Docker (`docker run -it --rm -p 5678:5678 n8nio/n8n`, avec l'URL MCP `http://host.docker.internal:8000/mcp`).
7. **Git et GitHub CLI absents.** Ils ont été installés avec `winget install Git.Git` et `winget install GitHub.cli`, en mode utilisateur.

## Code

### `collect.py`

8. **Résultats hors sujet : tri par citations remplacé par un tri par pertinence.** C'est la difficulté principale du projet.
   - **Symptôme :** le premier test `--requete "expected goals" --max 20` a enregistré *Global Cancer Statistics 2020 (GLOBOCAN)*, *SciPy 1.0*, *PRISMA-ScR*…
   - **Cause :** le paramètre `search` d'OpenAlex est une recherche plein texte (titre, résumé et texte intégral). Elle renvoie des millions de documents, par exemple 3 136 919 pour « expected goals ». Avec `sort=cited_by_count:desc`, les 200 premiers sont les articles les plus cités de toute la science qui contiennent ces mots quelque part, et non les plus pertinents.
   - **Comparaison de 4 stratégies** sur 3 requêtes :

     | Stratégie | Résultat |
     |---|---|
     | `search` + tri par citations (code d'origine) | hors sujet |
     | `search` + `sort=relevance_score:desc` | pertinent, et le nombre total de résultats est conservé |
     | filtre `title_and_abstract.search` + tri par citations | encore beaucoup de bruit (recommandations de cardiologie…) |
     | même filtre avec la phrase exacte | pertinent, mais trop restrictif (90 à 1 500 résultats) |
   - **Correction :** `"sort": "relevance_score:desc"`. Les 20 articles de test hors sujet ont été supprimés de la base (`TRUNCATE`) avant de relancer le test puis la collecte complète.
9. **`datetime.utcnow()` déprécié** depuis Python 3.12, ce qui affichait un `DeprecationWarning` à chaque collecte. Il est remplacé par la fonction `maintenant_utc()` de `db.py` (`datetime.now(timezone.utc)` sans fuseau, pour rester compatible avec les colonnes `DateTime` existantes).

### `mcp_server.py`

10. **Outil `veille_articles` : même problème de tri.** Son tri par défaut était `cited_by_count:desc`. Une question comme « les articles les plus cités sur les expected goals » aurait donc renvoyé GLOBOCAN à l'agent. L'outil récupère maintenant les 50 résultats les plus pertinents (`relevance_score:desc`), puis les trie localement selon le paramètre `tri` (citations, date ou pertinence). Le nom de l'outil et ses paramètres (`theme`, `depuis_annee`, `nombre`, `tri`) sont inchangés.

### `db.py`

11. **Colonne `brut` en `json` et non en `jsonb`.** Le commentaire et le README annonçaient du JSONB, mais `Column(JSON)` crée une colonne de type `json` sous PostgreSQL. Le type devient `JSON().with_variant(JSONB(), "postgresql")`, et la colonne existante a été convertie sans perte avec `ALTER TABLE articles ALTER COLUMN brut TYPE jsonb USING brut::jsonb`. SQLite garde le type JSON.
12. `datetime.utcnow` dans les valeurs par défaut des colonnes est remplacé par `maintenant_utc` (voir point 9).

## Fichiers ajoutés

- `test_mcp.py` : client `fastmcp.Client` qui vérifie les 10 outils et appelle `veille_articles`, `base_statistiques` et `base_rechercher`.
- `web/index.html` et routes `/` et `/api/*` dans `mcp_server.py` : interface web servie par le même serveur (http://localhost:8000/). Elle remplace n8n pour la démonstration visuelle, puisque n8n n'a pas pu être installé. Les routes appellent exactement les mêmes fonctions que les outils MCP (`veille_articles`, `base_rechercher`, `base_statistiques`, `base_articles_les_plus_cites`) et listent les outils exposés (`/api/outils`).
- `n8n/n8n_workflow.json` : workflow n8n importable (Chat Trigger → AI Agent, avec Google Gemini Chat Model et MCP Client Tool). Les types de nœuds et les noms de paramètres ont été vérifiés dans le code source de n8n (branche master) : `chatTrigger` v1.5, `agent` v3.1, `lmChatGoogleGemini` v1.2, `mcpClientTool` v1.4 (`endpointUrl`, `serverTransport: httpStreamable`, `authentication: none`, `include: all`).
- `docs/RESULTATS.md` : chiffres de la collecte et sorties du test MCP.
- `docs/collecte_sortie.txt` : sortie du terminal de `python collect.py`.
- Le dépôt a été rangé en dossiers (`docs/`, `n8n/`, `web/`, `sql/`). Les scripts Python restent à la racine pour garder les commandes `python collect.py`, `python mcp_server.py` et `python test_mcp.py`.

## Limites constatées (pour la partie critique du rapport)

- Même avec le tri par pertinence, les requêtes larges laissent passer quelques articles hors sujet très cités. Exemples dans le top 10 : *The Simons Observatory: science goals and forecasts* (cosmologie), *Goals of COPD treatment* (médecine), *Precision agriculture using IoT…*.
- `meta.count` (colonne `nb_resultats_api`) n'est pas un indicateur de volume fiable : la recherche plein texte compte tout document contenant les mots.
- La colonne `articles.requete` ne garde que la dernière requête qui a trouvé l'article (`merge`) : 1 620 articles récupérés, mais 1 560 uniques.
- Le tri par pertinence surreprésente les années récentes (370 articles en 2026, contre 85 en 2018).
