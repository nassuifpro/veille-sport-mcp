"""Collecte d'articles scientifiques sports analytics depuis l'API OpenAlex.

Usage :
    python collect.py                 # requêtes par défaut, 200 articles max par requête
    python collect.py --max 100       # limite par requête
    python collect.py --requete "expected goals"
"""
import argparse
import os
import time
import requests
from dotenv import load_dotenv

from db import (Article, Auteur, AuteurArticle, JournalCollecte, MotCle,
                Session, init_db, maintenant_utc)

load_dotenv()

BASE_URL = "https://api.openalex.org"
API_KEY = os.getenv("OPENALEX_API_KEY")

REQUETES_PAR_DEFAUT = [
    "football analytics",
    "soccer performance analysis",
    "expected goals",
    "player tracking data",
    "training load monitoring",
    "injury prediction athletes",
    "sports analytics machine learning",
    "talent identification football",
]

# Champs demandés à l'API : on évite de télécharger tout l'objet Work
CHAMPS = ",".join([
    "id", "doi", "title", "publication_year", "publication_date", "type",
    "language", "cited_by_count", "open_access", "primary_location",
    "authorships", "primary_topic", "keywords", "abstract_inverted_index",
])


def appel_api(endpoint, params, tentatives=5):
    """GET avec la clé API et un backoff exponentiel sur 429 / erreurs serveur."""
    params = dict(params)
    if API_KEY:
        params["api_key"] = API_KEY
    for i in range(tentatives):
        r = requests.get(f"{BASE_URL}{endpoint}", params=params, timeout=30)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503):
            attente = 2 ** i
            print(f"  HTTP {r.status_code}, nouvel essai dans {attente}s")
            time.sleep(attente)
            continue
        r.raise_for_status()
    raise RuntimeError(f"Échec après {tentatives} tentatives : {endpoint}")


def reconstruire_resume(index_inverse):
    """OpenAlex fournit le résumé sous forme d'index inversé {mot: [positions]}."""
    if not index_inverse:
        return None
    positions = {}
    for mot, pos_list in index_inverse.items():
        for p in pos_list:
            positions[p] = mot
    return " ".join(positions[p] for p in sorted(positions))


def court_id(url):
    return url.rsplit("/", 1)[-1] if url else None


def enregistrer(session, w, requete):
    loc = w.get("primary_location") or {}
    source = loc.get("source") or {}
    topic = w.get("primary_topic") or {}
    oa = w.get("open_access") or {}

    session.merge(Article(
        id=court_id(w["id"]),
        doi=w.get("doi"),
        titre=w.get("title"),
        annee=w.get("publication_year"),
        date_publication=w.get("publication_date"),
        type=w.get("type"),
        langue=w.get("language"),
        nb_citations=w.get("cited_by_count"),
        open_access=oa.get("is_oa"),
        statut_oa=oa.get("oa_status"),
        revue=source.get("display_name"),
        topic_principal=topic.get("display_name"),
        sous_domaine=(topic.get("subfield") or {}).get("display_name"),
        domaine=(topic.get("domain") or {}).get("display_name"),
        resume=reconstruire_resume(w.get("abstract_inverted_index")),
        requete=requete,
        date_collecte=maintenant_utc(),
        brut=w,
    ))

    vus = set()
    for a in w.get("authorships") or []:
        auteur = a.get("author") or {}
        aid = court_id(auteur.get("id"))
        if not aid or aid in vus:
            continue
        vus.add(aid)
        session.merge(Auteur(id=aid, nom=auteur.get("display_name"), orcid=auteur.get("orcid")))
        insts = a.get("institutions") or []
        session.merge(AuteurArticle(
            article_id=court_id(w["id"]),
            auteur_id=aid,
            position=a.get("author_position"),
            institution=insts[0].get("display_name") if insts else None,
            pays=(a.get("countries") or [None])[0],
        ))

    for k in w.get("keywords") or []:
        session.merge(MotCle(article_id=court_id(w["id"]),
                             mot_cle=k.get("display_name"), score=k.get("score")))


def collecter(requete, maximum=200, depuis="2018-01-01"):
    print(f"Requête : {requete!r}")
    params = {
        "search": requete,
        "filter": f"from_publication_date:{depuis},type:article|review",
        "select": CHAMPS,
        "per_page": 100,
        "cursor": "*",                     # pagination par curseur (nécessite une clé)
        # Tri par pertinence : la recherche plein texte d'OpenAlex renvoie des millions de
        # résultats ; trier par citations faisait remonter des articles hors sujet très cités
        # (GLOBOCAN, NumPy...). La pertinence garde les articles réellement sur le thème.
        "sort": "relevance_score:desc",
    }
    recuperes, total_api = 0, None
    with Session() as session:
        while recuperes < maximum and params["cursor"]:
            data = appel_api("/works", params)
            total_api = data["meta"]["count"]
            resultats = data["results"]
            if not resultats:
                break
            for w in resultats[: maximum - recuperes]:
                enregistrer(session, w, requete)
                recuperes += 1
            session.commit()
            params["cursor"] = data["meta"].get("next_cursor")
            time.sleep(0.2)                # politesse : < 10 requêtes/s
        session.add(JournalCollecte(requete=requete, nb_resultats_api=total_api,
                                    nb_recuperes=recuperes))
        session.commit()
    print(f"  {recuperes} articles enregistrés (sur {total_api} trouvés par l'API)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--requete", help="une requête unique au lieu de la liste par défaut")
    parser.add_argument("--max", type=int, default=200, help="articles max par requête")
    parser.add_argument("--depuis", default="2018-01-01", help="date de publication minimale")
    args = parser.parse_args()

    if not API_KEY:
        print("Attention : OPENALEX_API_KEY absente, quota très réduit et pagination limitée.")
    init_db()
    for q in ([args.requete] if args.requete else REQUETES_PAR_DEFAUT):
        collecter(q, args.max, args.depuis)
