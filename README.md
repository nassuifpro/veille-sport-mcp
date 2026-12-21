# Veille scientifique sports analytics
### OpenAlex × MCP × agent IA

Un analyste de club ou d'agence sportive interroge en langage naturel la littérature scientifique en *sports analytics* (expected goals, charge d'entraînement, prédiction de blessures, détection de talents…) pour alimenter sa veille.

![Interface web du projet](docs/captures/site_tableau_de_bord.png)

---

## Sommaire
1. [Architecture](#1-architecture)
2. [Démarrage rapide](#2-démarrage-rapide)
3. [Structure du dépôt](#3-structure-du-dépôt)
4. [Ce que fait l'application](#4-ce-que-fait-lapplication)
5. [Résultats de la collecte](#5-résultats-de-la-collecte)
6. [Agent IA n8n](#6-agent-ia-n8n)
7. [Choix techniques](#7-choix-techniques)
8. [Limites](#8-limites)

---

## 1. Architecture

```
 API OpenAlex ──► collect.py ──► PostgreSQL (veille_sport)
      ▲                                │
      │                                ▼
      └─────────────── mcp_server.py (FastMCP) ───────────────┐
                        │                                     │
           http://localhost:8000/mcp              http://localhost:8000/
                        │                                     │
           Agent IA (n8n, Claude Desktop,           Interface web
           MCP Inspector…)                          (navigateur)
```

| Étape | Rôle |
|---|---|
| **Collecte** (`collect.py`) | Interroge `/works` d'OpenAlex (recherche, filtres, pagination par curseur) et stocke les articles |
| **Stockage** (`db.py`) | Schéma relationnel PostgreSQL : `articles`, `auteurs`, `auteurs_articles`, `mots_cles`, `journal_collecte` |
| **Exposition** (`mcp_server.py`) | Serveur MCP : 6 outils générés depuis l'OpenAPI officielle d'OpenAlex + 4 outils métier, et une interface web |
| **Agent** (`n8n/`) | Workflow n8n : chat → agent IA (Gemini) → outils MCP |

## 2. Démarrage rapide

Prérequis : Python ≥ 3.11 et PostgreSQL. Commandes pour Windows / PowerShell.

```powershell
# 1. Installation
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # puis renseigner OPENALEX_API_KEY et le mot de passe dans DATABASE_URL

# 2. Collecte : 8 requêtes × 200 articles (les tables sont créées automatiquement)
python collect.py

# 3. Lancement : serveur MCP et interface web
python mcp_server.py
```

Ensuite :
- 🌐 **Interface web** : http://localhost:8000/
- 🔌 **Endpoint MCP** (pour un agent) : http://localhost:8000/mcp
- ✅ **Test du serveur**, dans un 2e terminal : `python test_mcp.py`

> Créer une clé OpenAlex gratuite : https://openalex.org/settings/api. Créer la base : `CREATE DATABASE veille_sport;`. Sans `DATABASE_URL`, SQLite est utilisé automatiquement.

## 3. Structure du dépôt

```
veille-sport-mcp/
├── collect.py               Collecte OpenAlex → base
├── db.py                    Modèle de données (SQLAlchemy)
├── mcp_server.py            Serveur MCP + interface web
├── test_mcp.py              Client de test du serveur MCP
├── requirements.txt
├── .env.example             Modèle de configuration (copier en .env)
├── web/
│   └── index.html           Interface web (tableau de bord + recherches)
├── n8n/
│   └── n8n_workflow.json    Agent IA importable dans n8n
├── sql/
│   └── requetes_exemples.sql
└── docs/
    ├── RESULTATS.md         Chiffres de la collecte + sortie du test MCP
    ├── CHANGEMENTS.md       Difficultés rencontrées et corrections
    ├── collecte_sortie.txt  Sortie du terminal de la collecte
    └── captures/            Captures d'écran
```

## 4. Ce que fait l'application

### Interface web (http://localhost:8000/)
- Indicateurs : nombre d'articles, d'auteurs, part en open access, nombre d'outils MCP
- Graphiques : articles par année, revues principales, pays des auteurs
- **Veille en direct** sur OpenAlex (outil `veille_articles`)
- **Recherche dans la base** (outil `base_rechercher`) et articles les plus cités

![Recherches dans l'interface](docs/captures/site_recherches.png)

### Outils MCP exposés (10)

| Outil | Origine | Description |
|---|---|---|
| `veille_articles` | métier | Recherche compacte sur OpenAlex : titre, année, citations, revue, 3 auteurs, DOI |
| `base_rechercher` | métier (base) | Mot-clé dans les titres et résumés stockés |
| `base_statistiques` | métier (base) | Volumes par année, revues, topics, pays, % open access |
| `base_articles_les_plus_cites` | métier (base) | Classement par citations |
| `openalex_lister_articles` | OpenAPI → `GET /works` | Recherche brute (search, filter, select, per_page) |
| `openalex_detail_article` | OpenAPI → `GET /works/{id}` | Fiche complète d'un article |
| `openalex_lister_auteurs` | OpenAPI → `GET /authors` | Auteurs |
| `openalex_detail_auteur` | OpenAPI → `GET /authors/{id}` | Fiche d'un auteur |
| `openalex_lister_topics` | OpenAPI → `GET /topics` | Thématiques |
| `openalex_lister_revues` | OpenAPI → `GET /sources` | Revues |

## 5. Résultats de la collecte

| Indicateur | Valeur |
|---|---|
| Articles uniques | **1 560** |
| Auteurs | **4 973** |
| Mots-clés (liens article–mot-clé / distincts) | **13 402** / 5 155 |
| Articles en open access | **82,3 %** |
| Articles avec résumé | 91,7 % |

Le détail (journal de collecte, articles par année, top revues, pays, articles les plus cités) est dans [docs/RESULTATS.md](docs/RESULTATS.md).

## 6. Agent IA n8n

Le workflow [n8n/n8n_workflow.json](n8n/n8n_workflow.json) relie **Chat Trigger → AI Agent**, avec un **Google Gemini Chat Model** et un **MCP Client Tool** (endpoint `http://localhost:8000/mcp`, transport HTTP Streamable).

1. `npx n8n` (Node.js ≥ 20), puis ouvrir http://localhost:5678.
2. *Create workflow* → **⋯** → *Import from File…* → `n8n/n8n_workflow.json`.
3. Nœud *Google Gemini Chat Model* → *Create new credential*, puis coller une clé gratuite créée sur https://aistudio.google.com/apikey.
4. *Open chat* et poser une question, par exemple : « Quels sont les articles les plus cités sur les expected goals depuis 2022 ? »

Message système de l'agent, déjà inclus dans le workflow :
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

> **Implémentation partielle.** Sur la machine de développement, n8n (plus de 3 Go installé) n'a pas pu être installé faute de place disque : voir [docs/CHANGEMENTS.md](docs/CHANGEMENTS.md). La chaîne agent → MCP est démontrée par `test_mcp.py` et par **MCP Inspector** (`npx @modelcontextprotocol/inspector`, transport *streamable-http*, URL `http://localhost:8000/mcp`), qui découvrent et appellent les outils comme le ferait un agent.

## 7. Choix techniques

- **Liste blanche de routes** (`RouteMap`) : la spécification OpenAlex compte plus de 50 routes. Les exposer toutes noierait l'agent.
- **Clé API masquée** : le serveur retire `api_key` de la spécification et l'injecte lui-même dans le client HTTP. L'agent (et donc le LLM) ne voit jamais la clé.
- **Tri par pertinence** : la recherche plein texte d'OpenAlex renvoie des millions de résultats. Trier directement par citations faisait remonter des articles hors sujet (statistiques du cancer, NumPy…).
- **Outil `veille_articles`** : les outils générés depuis l'OpenAPI renvoient des JSON volumineux qui saturent le contexte du LLM. L'outil métier ne renvoie que l'essentiel.
- **`validate_output=False`** : les réponses réelles d'OpenAlex ne respectent pas toujours le schéma publié.
- **Colonne `brut` en JSONB** : la réponse brute de l'API est conservée et peut être interrogée en SQL (`brut->'primary_location'->...`).

## 8. Limites

- La recherche plein texte reste large : quelques articles hors sujet très cités subsistent (cosmologie, médecine).
- `nb_resultats_api` (le `meta.count` d'OpenAlex) surestime le volume réel du sujet.
- Le tri par pertinence surreprésente les années récentes.
- Il manque le résumé pour environ 8 % des articles (les éditeurs ne le diffusent pas).
- La qualité de l'agent dépend du LLM : un petit modèle peut appeler les outils bruts sans `select`.

Toutes les difficultés et corrections sont détaillées dans [docs/CHANGEMENTS.md](docs/CHANGEMENTS.md).
