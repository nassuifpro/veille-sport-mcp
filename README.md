# Veille scientifique sports analytics : OpenAlex × MCP × agent IA

**Usage :** permettre à un analyste d'un club ou d'une agence sportive d'interroger en langage naturel la littérature scientifique en sports analytics (expected goals, charge d'entraînement, prédiction de blessures…) pour alimenter sa veille.

```
OpenAlex API ──► collect.py ──► PostgreSQL ◄──┐
     ▲                                        │
     └──────── mcp_server.py (FastMCP) ───────┘
                    ▲  http://localhost:8000/mcp
                    │
              Agent n8n (AI Agent + MCP Client Tool + LLM)
```

| Fichier | Rôle |
|---|---|
| `collect.py` | Interroge `/works` (recherche, filtres, pagination par curseur) et stocke les articles |
| `db.py` | Schéma relationnel : `articles`, `auteurs`, `auteurs_articles`, `mots_cles`, `journal_collecte` |
| `mcp_server.py` | Serveur MCP : 6 outils générés depuis l'OpenAPI officielle + 4 outils métier |
| `sql/requetes_exemples.sql` | Requêtes SQL pour les captures du rapport |

---

## 1. Installation (Windows, Python 3.11 ou plus)

```powershell
cd veille-sport-mcp
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux : source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux : cp .env.example .env
```

Dans `.env` :
- **OPENALEX_API_KEY** : clé gratuite. Créer un compte sur openalex.org, puis la copier depuis openalex.org/settings/api. Sans clé, le quota est minime et la pagination par curseur est impossible.
- **DATABASE_URL** : créer d'abord la base (`CREATE DATABASE veille_sport;` dans pgAdmin). Si PostgreSQL pose problème, laisser la ligne vide : SQLite sera utilisé automatiquement.

## 2. Collecte

```powershell
python collect.py --max 200          # 8 requêtes × 200 articles max ≈ 1 600 articles
python collect.py --requete "expected goals" --max 100
```

Les tables sont créées automatiquement. Une collecte relancée met les articles à jour sans doublon (`merge` sur la clé primaire OpenAlex).

## 3. Serveur MCP

```powershell
python mcp_server.py                 # HTTP : http://localhost:8000/mcp
python mcp_server.py --stdio         # stdio (Claude Desktop, etc.)
```

Au premier lancement, la spécification OpenAPI est téléchargée et mise en cache dans `openalex_openapi.json`.

**Test sans agent (et capture d'écran) : MCP Inspector**
```powershell
npx @modelcontextprotocol/inspector
```
Choisir *Transport : Streamable HTTP*, URL `http://localhost:8000/mcp`, puis *Connect*, onglet *Tools*, *List Tools*. Lancer ensuite `veille_articles` avec `theme = expected goals`.

### Outils exposés

| Outil | Origine | Description |
|---|---|---|
| `openalex_lister_articles` | OpenAPI → `GET /works` | recherche brute (search, filter, select, per_page) |
| `openalex_detail_article` | OpenAPI → `GET /works/{id}` | fiche complète d'un article |
| `openalex_lister_auteurs` / `openalex_detail_auteur` | OpenAPI → `/authors` | auteurs |
| `openalex_lister_topics` | OpenAPI → `/topics` | thématiques |
| `openalex_lister_revues` | OpenAPI → `/sources` | revues |
| `veille_articles` | métier | recherche compacte : titre, année, citations, revue, 3 auteurs, DOI |
| `base_rechercher` | métier (BDD) | mot-clé dans les titres et résumés stockés |
| `base_statistiques` | métier (BDD) | volumes par année, top revues, topics, pays, % open access |
| `base_articles_les_plus_cites` | métier (BDD) | classement par citations |

Choix techniques à expliquer dans le rapport :
- **Liste blanche de routes** (`RouteMap`) : la spécification compte plus de 50 routes (changefiles, rate-limit…). Les exposer toutes noierait l'agent.
- **Clé API masquée** : la spécification déclare `api_key` obligatoire sur chaque route. Le serveur la retire de la spécification et l'injecte dans le client HTTP. L'agent (et donc le LLM) ne voit jamais la clé.
- **`validate_output=False`** : les réponses réelles ne respectent pas toujours le schéma publié.
- **Outil `veille_articles`** : les outils générés renvoient des objets JSON très volumineux qui saturent le contexte du LLM. L'outil métier ne renvoie que l'essentiel.

## 4. Agent n8n

1. Lancer n8n : `npx n8n` (Node.js 20 ou plus), puis ouvrir http://localhost:5678.
   Avec Docker : `docker run -it --rm -p 5678:5678 n8nio/n8n`. Dans ce cas, l'URL MCP devient `http://host.docker.internal:8000/mcp`.
2. Créer un workflow avec 4 nœuds :
   - **When chat message received** (Chat Trigger)
   - **AI Agent**, relié au trigger
   - sous *Chat Model* : **Google Gemini Chat Model**, avec une clé gratuite sur aistudio.google.com (ou OpenAI)
   - sous *Tool* : **MCP Client Tool**. *Endpoint* : `http://localhost:8000/mcp`, *Server Transport* : HTTP Streamable, *Authentication* : None, *Tools to include* : All
   - (optionnel) sous *Memory* : **Simple Memory**
3. Dans *AI Agent*, puis *Options*, puis *System Message* :

```
Tu es un assistant de veille scientifique pour un data analyst d'un club de football.
Réponds en français. Les articles sont surtout en anglais : traduis le thème en anglais
avant d'appeler les outils.
- Pour une recherche sur un thème, utilise d'abord veille_articles.
- Pour des chiffres sur le corpus déjà collecté, utilise base_statistiques,
  base_rechercher ou base_articles_les_plus_cites.
- N'utilise openalex_lister_articles qu'avec le paramètre select
  (ex. "id,title,publication_year,cited_by_count") et per_page ≤ 10.
Cite toujours le titre, l'année, la revue et le DOI. N'invente jamais un article.
```

4. Cliquer sur *Open chat*. Questions de démonstration :
   - « Quels sont les articles les plus cités sur les expected goals depuis 2022 ? »
   - « Trouve les publications les plus récentes sur la charge d'entraînement chez les footballeurs. »
   - « Dans ma base, combien d'articles par année et quelles revues dominent ? »
   - « Y a-t-il des articles sur la détection de talents dans ma base ? Donne les 5 plus cités. »

Pour le rapport, faire des captures du workflow, de la conversation et des étapes de l'agent (n8n affiche les appels d'outils dans les logs du nœud AI Agent).

## 5. Exemples de requêtes HTTP (pour le rapport)

```
GET https://api.openalex.org/works?search=expected%20goals
    &filter=from_publication_date:2018-01-01,type:article|review
    &select=id,title,publication_year,cited_by_count
    &sort=cited_by_count:desc&per_page=10&api_key=VOTRE_CLE

GET https://api.openalex.org/works/W2741809807?api_key=VOTRE_CLE
GET https://api.openalex.org/works?search=training%20load&group_by=publication_year&api_key=VOTRE_CLE
GET https://api.openalex.org/rate-limit?api_key=VOTRE_CLE
```

## 6. Limites connues

- Quota de la clé gratuite : budget quotidien limité. Une recherche consomme plus qu'une lecture par identifiant.
- Résumés absents pour une partie des articles (éditeurs qui ne les diffusent pas).
- La recherche plein texte d'OpenAlex est large : certains résultats parlent d'autres sports ou de football américain.
- L'agent dépend de la qualité du LLM pour choisir le bon outil. Un petit modèle peut appeler les outils bruts sans `select`.
