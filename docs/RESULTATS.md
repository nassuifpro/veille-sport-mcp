# Résultats de la collecte (base PostgreSQL `veille_sport`)

## 1. Volumes

| Indicateur | Valeur |
|---|---|
| Articles (uniques) | 1560 |
| Auteurs (uniques) | 4973 |
| Liens auteur–article (`auteurs_articles`) | 5886 |
| Mots-clés (lignes article–mot-clé, `mots_cles`) | 13402 |
| Mots-clés distincts | 5155 |
| Articles avec résumé | 1430 (91.7 %) |
| Articles en open access | 1284 (82.3 %) |

Les requêtes ont récupéré 1620 articles au total, mais certains articles répondent à plusieurs requêtes. Après dédoublonnage sur l'identifiant OpenAlex (`merge`), il reste 1560 articles uniques.

## 2. Journal de collecte (`journal_collecte`)

```sql
SELECT requete, nb_resultats_api, nb_recuperes, date FROM journal_collecte ORDER BY date;
```

| requete | nb_resultats_api | nb_recuperes | date |
|---|---|---|---|
| expected goals | 3136919 | 20 | 2026-12-18 10:29 |
| football analytics | 54204 | 200 | 2026-12-18 10:29 |
| soccer performance analysis | 103221 | 200 | 2026-12-18 10:29 |
| expected goals | 3136919 | 200 | 2026-12-18 10:29 |
| player tracking data | 253026 | 200 | 2026-12-18 10:30 |
| training load monitoring | 600307 | 200 | 2026-12-18 10:30 |
| injury prediction athletes | 31963 | 200 | 2026-12-18 10:30 |
| sports analytics machine learning | 56837 | 200 | 2026-12-18 10:30 |
| talent identification football | 11747 | 200 | 2026-12-18 10:30 |

La ligne 1 correspond au test de l'étape 3 (`--max 20`). Les 8 lignes suivantes correspondent à la collecte complète (`python collect.py`, 200 articles maximum par requête, publiés depuis 2018). `nb_resultats_api` est le `meta.count` renvoyé par OpenAlex. Pour « expected goals » et « training load monitoring », ce chiffre est très élevé parce que la recherche plein texte compte tout document contenant ces mots.

## 3. Articles par année

```sql
SELECT annee, COUNT(*) AS nb_articles FROM articles GROUP BY annee ORDER BY annee;
```

| annee | nb_articles |
|---|---|
| 2018 | 85 |
| 2019 | 101 |
| 2020 | 118 |
| 2021 | 136 |
| 2022 | 170 |
| 2023 | 131 |
| 2024 | 191 |
| 2025 | 258 |
| 2026 | 370 |

## 4. Top 10 des revues

```sql
SELECT revue, COUNT(*) AS n FROM articles WHERE revue IS NOT NULL GROUP BY revue ORDER BY n DESC LIMIT 10;
```

| revue | n |
|---|---|
| International Journal of Sports Science & Coaching | 40 |
| Zenodo (CERN European Organization for Nuclear Research) | 30 |
| Frontiers in Sports and Active Living | 29 |
| Frontiers in Psychology | 27 |
| Sports | 27 |
| PLoS ONE | 25 |
| Applied Sciences | 25 |
| Journal of Sports Sciences | 24 |
| Scientific Reports | 24 |
| The Journal of Strength and Conditioning Research | 23 |

## 5. Top 10 des pays des auteurs (nombre d'articles distincts)

```sql
SELECT pays, COUNT(DISTINCT article_id) AS n FROM auteurs_articles WHERE pays IS NOT NULL GROUP BY pays ORDER BY n DESC LIMIT 10;
```

| pays | n |
|---|---|
| US | 179 |
| GB | 169 |
| CN | 151 |
| ES | 107 |
| AU | 93 |
| IN | 91 |
| DE | 68 |
| BR | 67 |
| PT | 54 |
| ID | 53 |

Code pays ISO 3166-1 alpha-2 de la première institution déclarée par chaque auteur.

## 6. Top 10 des articles les plus cités

```sql
SELECT titre, annee, nb_citations, revue FROM articles ORDER BY nb_citations DESC LIMIT 10;
```

| titre | annee | nb_citations | revue |
|---|---|---|---|
| Machine learning and deep learning | 2021 | 4505 | Electronic Markets |
| The Simons Observatory: science goals and forecasts | 2019 | 2219 | Journal of Cosmology and Astroparticle Physics |
| Talent Identification and Development in Male Football: A Systematic Review | 2018 | 794 | Sports Medicine |
| Precision agriculture using IoT data analytics and machine learning | 2021 | 737 | Journal of King Saud University - Computer and Information Sciences |
| Current Approaches to the Use of Artificial Intelligence for Injury Risk Assessment and Performance Prediction in Team Sports: a Systematic Review | 2019 | 661 | Sports Medicine - Open |
| Athletes and Supplements: Prevalence and Perspectives | 2018 | 592 | International Journal of Sport Nutrition and Exercise Metabolism |
| Machine learning methods in sport injury prediction and prevention: a systematic review | 2021 | 553 | Journal of Experimental Orthopaedics |
| Goals of COPD treatment: Focus on symptoms and exacerbations | 2020 | 507 | Respiratory Medicine |
| Challenges and [Possible] Solutions to Optimizing Talent Identification and Development in Sport | 2020 | 469 | Frontiers in Psychology |
| Talent identification and development in soccer since the millennium | 2020 | 465 | Journal of Sports Sciences |

## 7. Part d'open access par année

```sql
SELECT annee, COUNT(*) AS nb_articles, ROUND(100.0 * AVG(CASE WHEN open_access THEN 1 ELSE 0 END), 1) AS pct_oa FROM articles GROUP BY annee ORDER BY annee;
```

| annee | nb_articles | pct_oa |
|---|---|---|
| 2018 | 85 | 70.6 |
| 2019 | 101 | 70.3 |
| 2020 | 118 | 67.8 |
| 2021 | 136 | 77.2 |
| 2022 | 170 | 85.3 |
| 2023 | 131 | 88.5 |
| 2024 | 191 | 82.7 |
| 2025 | 258 | 86.8 |
| 2026 | 370 | 87.8 |

Sur l'ensemble du corpus, **82.3 %** des articles sont en open access.

## 8. Requête JSONB (PostgreSQL) sur la réponse brute

```sql
SELECT id, brut->'primary_location'->'source'->>'display_name' AS revue FROM articles LIMIT 5;
```

| id | revue |
|---|---|
| W4376474100 | Vestnik Tomskogo gosudarstvennogo universiteta |
| W7219449260 | RBFF - Revista Brasileira de Futsal e Futebol |
| W4406357057 | Journal of Cultural Heritage |
| W2799884944 | Journal of Sports Analytics |
| W4293173739 | Neural Computing and Applications |

## 9. Test du serveur MCP (`python test_mcp.py`)

Le serveur `python mcp_server.py` tourne sur http://localhost:8000/mcp. Le client `fastmcp.Client` liste les outils (10 attendus) puis appelle `veille_articles`, `base_statistiques` et `base_rechercher`.

```text
=== 10 outils exposés ===
- veille_articles : Recherche compacte d'articles scientifiques récents sur un thème (en anglais de préférence,
- base_rechercher : Cherche un mot-clé dans les titres et résumés des articles déjà stockés dans la base locale.
- base_statistiques : Indicateurs sur la base locale : volume, articles par année, revues, topics et pays principaux.
- base_articles_les_plus_cites : Articles les plus cités de la base locale depuis une année donnée.
- openalex_lister_articles : Get a list of scholarly works with optional filtering, searching, sorting, and pagination. Works inc
- openalex_detail_article : Retrieve a single work by its OpenAlex ID or external ID (DOI, PMID, PMCID, MAG ID). External IDs ca
- openalex_lister_auteurs : Get a list of authors with optional filtering, searching, sorting, and pagination.
- openalex_detail_auteur : Retrieve a single author by OpenAlex ID or ORCID.
- openalex_lister_revues : Get a list of sources (journals, repositories, conferences) with optional filtering, searching, sort
- openalex_lister_topics : Get a list of topics with optional filtering, searching, sorting, and pagination. Topics are researc

=== veille_articles(theme="expected goals", nombre=5) ===
{
  "result": [
    {
      "id": "W4362602314",
      "titre": "Expected goals in football: Improving model performance and demonstrating value",
      "annee": 2023,
      "citations": 169,
      "revue": "PLoS ONE",
      "auteurs": [
        "James Mead",
        "Anthony O’Hare",
        "Paul McMenemy"
      ],
      "open_access": true,
      "doi": "https://doi.org/10.1371/journal.pone.0282295"
    },
    {
      "id": "W4386295816",
      "titre": "A machine learning approach for player and position adjusted expected goals in football (soccer)",
      "annee": 2023,
      "citations": 93,
      "revue": "Franklin Open",
      "auteurs": [
        "James H. Hewitt",
        "Oktay Karakuş"
      ],
      "open_access": true,
      "doi": "https://doi.org/10.1016/j.fraope.2023.100034"
    },
    {
      "id": "W4399689857",
      "titre": "Bayes-xG: player and position correction on expected goals (xG) using Bayesian hierarchical approach",
      "annee": 2024,
      "citations": 37,
      "revue": "Frontiers in Sports and Active Living",
      "auteurs": [
        "Alexander Scholtes",
        "Oktay Karakuş"
      ],
      "open_access": true,
      "doi": "https://doi.org/10.3389/fspor.2024.1348983"
    },
    {
      "id": "W4401945311",
      "titre": "An Expected Goals on Target (xGOT) Metric as a New Metric for Analyzing Elite Soccer Player Performance",
      "annee": 2024,
      "citations": 25,
      "revue": "Data",
      "auteurs": [
        "Anselmo Ruiz-de-Alarcón-Quintero",
        "Blanca De-la-Cruz-Torres"
      ],
      "open_access": true,
      "doi": "https://doi.org/10.3390/data9090102"
    },
    {
      "id": "W4404253147",
      "titre": "Beyond xG: A Dual Prediction Model for Analyzing Player Performance Through Expected and Actual Goals in European Soccer Leagues",
      "annee": 2024,
      "citations": 15,
      "revue": "Applied Sciences",
      "auteurs": [
        "Davronbek Malikov",
        "Jaeho Kim"
      ],
      "open_access": true,
      "doi": "https://doi.org/10.3390/app142210390"
    }
  ]
}

=== base_statistiques() ===
{
  "nb_articles": 1560,
  "nb_auteurs": 4973,
  "part_open_access_pct": 82.3,
  "articles_par_annee": {
    "2018": 85,
    "2019": 101,
    "2020": 118,
    "2021": 136,
    "2022": 170,
    "2023": 131,
    "2024": 191,
    "2025": 258,
    "2026": 370
  },
  "top_revues": {
    "International Journal of Sports Science & Coaching": 40,
    "Zenodo (CERN European Organization for Nuclear Research)": 30,
    "Frontiers in Sports and Active Living": 29,
    "Frontiers in Psychology": 27,
    "Sports": 27,
    "PLoS ONE": 25,
    "Applied Sciences": 25,
    "Journal of Sports Sciences": 24,
    "Scientific Reports": 24,
    "The Journal of Strength and Conditioning Research": 23
  },
  "top_topics": {
    "Sports Performance and Training": 540,
    "Sports Analytics and Performance": 295,
    "Sports injuries and prevention": 150,
    "Sport Psychology and Performance": 149,
    "Video Surveillance and Tracking Methods": 45,
    "Knee injuries and reconstruction techniques": 24,
    "Sociology, History and Politics of Sport": 23,
    "Gambling Behavior and Treatments": 18,
    "Artificial Intelligence Applications": 10,
    "Sports Dynamics and Biomechanics": 10
  },
  "top_pays": {
    "US": 179,
    "GB": 169,
    "CN": 151,
    "ES": 107,
    "AU": 93,
    "IN": 91,
    "DE": 68,
    "BR": 67,
    "PT": 54,
    "ID": 53
  }
}

=== base_rechercher(mot_cle="talent") ===
{
  "result": [
    {
      "id": "W2782217290",
      "titre": "Talent Identification and Development in Male Football: A Systematic Review",
      "annee": 2018,
      "citations": 794,
      "revue": "Sports Medicine",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.1007/s40279-017-0851-7"
    },
    {
      "id": "W3016353430",
      "titre": "Challenges and [Possible] Solutions to Optimizing Talent Identification and Development in Sport",
      "annee": 2020,
      "citations": 469,
      "revue": "Frontiers in Psychology",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.3389/fpsyg.2020.00664"
    },
    {
      "id": "W3036365260",
      "titre": "Talent identification and development in soccer since the millennium",
      "annee": 2020,
      "citations": 465,
      "revue": "Journal of Sports Sciences",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.1080/02640414.2020.1766647"
    },
    {
      "id": "W2945185040",
      "titre": "Methodological Issues in Soccer Talent Identification Research",
      "annee": 2019,
      "citations": 229,
      "revue": "Sports Medicine",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.1007/s40279-019-01113-w"
    },
    {
      "id": "W4223929433",
      "titre": "Genetics and sports performance: the present and future in the identification of talent for sports based on DNA testing",
      "annee": 2022,
      "citations": 189,
      "revue": "European Journal of Applied Physiology",
      "topic": "Genetics and Physical Performance",
      "doi": "https://doi.org/10.1007/s00421-022-04945-z"
    },
    {
      "id": "W4221041148",
      "titre": "Machine learning application in soccer: a systematic review",
      "annee": 2022,
      "citations": 175,
      "revue": "Biology of Sport",
      "topic": "Sports Analytics and Performance",
      "doi": "https://doi.org/10.5114/biolsport.2023.112970"
    },
    {
      "id": "W3134327561",
      "titre": "Training Design, Performance Analysis, and Talent Identification—A Systematic Review about the Most Relevant Variables through the Principal Component Analysis in Soccer, Basketball, and Rugby",
      "annee": 2021,
      "citations": 170,
      "revue": "International Journal of Environmental Research and Public Health",
      "topic": "Sports Performance and Training",
      "doi": "https://doi.org/10.3390/ijerph18052642"
    },
    {
      "id": "W2809991439",
      "titre": "Creating a framework for talent identification and development in emerging football nations",
      "annee": 2018,
      "citations": 137,
      "revue": "Science and Medicine in Football",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.1080/24733938.2018.1489141"
    },
    {
      "id": "W2789483626",
      "titre": "Junior-elite football: time to re-position talent identification?",
      "annee": 2018,
      "citations": 136,
      "revue": "Soccer and Society",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.1080/14660970.2018.1432389"
    },
    {
      "id": "W3000058278",
      "titre": "Waste Reduction Strategies: Factors Affecting Talent Wastage and the Efficacy of Talent Selection in Sport",
      "annee": 2020,
      "citations": 125,
      "revue": "Frontiers in Psychology",
      "topic": "Sport Psychology and Performance",
      "doi": "https://doi.org/10.3389/fpsyg.2019.02925"
    }
  ]
}
```
