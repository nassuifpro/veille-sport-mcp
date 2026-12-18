-- Requêtes à lancer dans pgAdmin / DBeaver pour les captures d'écran du rapport

-- 1. Volume collecté par requête (traçabilité de la collecte)
SELECT requete, nb_resultats_api, nb_recuperes, date
FROM journal_collecte ORDER BY date;

-- 2. Production scientifique par année
SELECT annee, COUNT(*) AS nb_articles
FROM articles GROUP BY annee ORDER BY annee;

-- 3. Les 10 articles les plus cités
SELECT titre, annee, nb_citations, revue
FROM articles ORDER BY nb_citations DESC LIMIT 10;

-- 4. Revues les plus présentes
SELECT revue, COUNT(*) AS n
FROM articles WHERE revue IS NOT NULL
GROUP BY revue ORDER BY n DESC LIMIT 10;

-- 5. Pays des auteurs (nombre d'articles distincts)
SELECT pays, COUNT(DISTINCT article_id) AS n
FROM auteurs_articles WHERE pays IS NOT NULL
GROUP BY pays ORDER BY n DESC LIMIT 10;

-- 6. Part d'open access par année
SELECT annee, ROUND(100.0 * AVG(CASE WHEN open_access THEN 1 ELSE 0 END), 1) AS pct_oa
FROM articles GROUP BY annee ORDER BY annee;

-- 7. (PostgreSQL) interroger la réponse brute stockée en JSON
SELECT id, brut->'primary_location'->'source'->>'display_name' AS revue
FROM articles LIMIT 5;
