"""Serveur MCP « Veille sports analytics ».

1. Outils générés automatiquement depuis la spécification OpenAPI officielle d'OpenAlex
   (FastMCP.from_openapi), filtrés sur quelques routes utiles.
2. Outils métier ajoutés à la main : une recherche compacte sur l'API
   et des requêtes sur la base locale remplie par collect.py.

3. Une interface web (http://localhost:8000/) qui appelle les mêmes fonctions que les outils.

Lancement :
    python mcp_server.py            # MCP : http://localhost:8000/mcp ; site : http://localhost:8000/
    python mcp_server.py --stdio    # stdio (Claude Desktop, MCP Inspector en mode stdio)
"""
import json
import os
import re
import sys
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap
from sqlalchemy import desc, func, or_
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse

from db import Article, AuteurArticle, Auteur, Session, init_db

load_dotenv()

API_KEY = os.getenv("OPENALEX_API_KEY", "")
SPEC_URL = "https://developers.openalex.org/api-reference/openapi.json"
SPEC_CACHE = Path(__file__).with_name("openalex_openapi.json")
PARAMS_MASQUES = {"api_key", "mailto"}  # injectés par le serveur, jamais exposés à l'agent


# --------------------------------------------------------------------------
# 1. Chargement et nettoyage de la spécification OpenAPI
# --------------------------------------------------------------------------
def charger_spec():
    if SPEC_CACHE.exists():
        return json.loads(SPEC_CACHE.read_text(encoding="utf-8"))
    r = httpx2.get(SPEC_URL, follow_redirects=True, timeout=30)
    r.raise_for_status()
    SPEC_CACHE.write_text(r.text, encoding="utf-8")
    return r.json()


def retirer_cle_api(spec):
    """Retire api_key/mailto de toutes les opérations : la clé est ajoutée par le client HTTP."""
    params_comp = spec.get("components", {}).get("parameters", {})

    def nom_param(p):
        if "$ref" in p:
            return params_comp.get(p["$ref"].rsplit("/", 1)[-1], {}).get("name")
        return p.get("name")

    for item in spec.get("paths", {}).values():
        for cle, op in list(item.items()):
            if cle == "parameters" and isinstance(op, list):
                item[cle] = [p for p in op if nom_param(p) not in PARAMS_MASQUES]
            elif isinstance(op, dict):
                op.pop("security", None)
                op["parameters"] = [p for p in op.get("parameters", [])
                                    if nom_param(p) not in PARAMS_MASQUES]
    spec.pop("security", None)
    return spec


spec = retirer_cle_api(charger_spec())

client = httpx2.AsyncClient(
    base_url="https://api.openalex.org",
    params={"api_key": API_KEY} if API_KEY else None,
    timeout=30.0,
)

# Liste blanche : seules ces routes deviennent des outils, tout le reste est exclu
ROUTES = [
    RouteMap(methods=["GET"], pattern=r"^/works$", mcp_type=MCPType.TOOL),
    RouteMap(methods=["GET"], pattern=r"^/works/\{id\}$", mcp_type=MCPType.TOOL),
    RouteMap(methods=["GET"], pattern=r"^/authors$", mcp_type=MCPType.TOOL),
    RouteMap(methods=["GET"], pattern=r"^/authors/\{id\}$", mcp_type=MCPType.TOOL),
    RouteMap(methods=["GET"], pattern=r"^/topics$", mcp_type=MCPType.TOOL),
    RouteMap(methods=["GET"], pattern=r"^/sources$", mcp_type=MCPType.TOOL),
    RouteMap(mcp_type=MCPType.EXCLUDE),
]

NOMS = {
    "listWorks": "openalex_lister_articles",
    "getWork": "openalex_detail_article",
    "listAuthors": "openalex_lister_auteurs",
    "getAuthor": "openalex_detail_auteur",
    "listTopics": "openalex_lister_topics",
    "listSources": "openalex_lister_revues",
}

mcp = FastMCP.from_openapi(
    openapi_spec=spec,
    client=client,
    name="Veille sports analytics (OpenAlex)",
    route_maps=ROUTES,
    mcp_names=NOMS,
    validate_output=False,   # les réponses réelles ne collent pas toujours au schéma publié
)


# --------------------------------------------------------------------------
# 2. Outils métier
# --------------------------------------------------------------------------
@mcp.tool
async def veille_articles(theme: str, depuis_annee: int = 2022, nombre: int = 10,
                          tri: str = "cited_by_count:desc") -> list[dict]:
    """Recherche compacte d'articles scientifiques récents sur un thème (en anglais de préférence,
    ex. 'expected goals', 'training load'). Renvoie titre, année, citations, revue, auteurs, DOI.
    tri : 'cited_by_count:desc' (les plus cités), 'publication_date:desc' (les plus récents)
    ou 'relevance_score:desc' (les plus pertinents), appliqué aux 50 résultats les plus pertinents."""
    # La recherche plein texte renvoie des millions de résultats : trier directement par
    # citations ferait remonter des articles hors sujet très cités. On prend donc d'abord
    # les 50 résultats les plus pertinents, puis on les trie selon `tri`.
    params = {
        "search": theme,
        "filter": f"from_publication_date:{depuis_annee}-01-01,type:article|review",
        "select": "id,doi,title,publication_year,publication_date,cited_by_count,"
                  "primary_location,authorships,open_access",
        "per_page": 50,
        "sort": "relevance_score:desc",
    }
    r = await client.get("/works", params=params)
    r.raise_for_status()
    works = r.json()["results"]
    if tri.startswith("cited_by_count"):
        works.sort(key=lambda w: w.get("cited_by_count") or 0, reverse=True)
    elif tri.startswith("publication_date"):
        works.sort(key=lambda w: w.get("publication_date") or "", reverse=True)
    resultats = []
    for w in works[: max(1, min(nombre, 25))]:
        source = ((w.get("primary_location") or {}).get("source") or {})
        resultats.append({
            "id": w["id"].rsplit("/", 1)[-1],
            "titre": w.get("title"),
            "annee": w.get("publication_year"),
            "citations": w.get("cited_by_count"),
            "revue": source.get("display_name"),
            "auteurs": [a["author"]["display_name"] for a in (w.get("authorships") or [])[:3]],
            "open_access": (w.get("open_access") or {}).get("is_oa"),
            "doi": w.get("doi"),
        })
    return resultats


@mcp.tool
def base_rechercher(mot_cle: str, limite: int = 10) -> list[dict]:
    """Cherche un mot-clé dans les titres et résumés des articles déjà stockés dans la base locale."""
    motif = f"%{mot_cle}%"
    with Session() as s:
        lignes = (s.query(Article)
                  .filter(or_(Article.titre.ilike(motif), Article.resume.ilike(motif)))
                  .order_by(desc(Article.nb_citations)).limit(limite).all())
        return [{"id": a.id, "titre": a.titre, "annee": a.annee, "citations": a.nb_citations,
                 "revue": a.revue, "topic": a.topic_principal, "doi": a.doi} for a in lignes]


@mcp.tool
def base_statistiques() -> dict:
    """Indicateurs sur la base locale : volume, articles par année, revues, topics et pays principaux."""
    with Session() as s:
        par_annee = s.query(Article.annee, func.count()).group_by(Article.annee).order_by(Article.annee).all()
        revues = (s.query(Article.revue, func.count().label("n")).filter(Article.revue.isnot(None))
                  .group_by(Article.revue).order_by(desc("n")).limit(10).all())
        topics = (s.query(Article.topic_principal, func.count().label("n"))
                  .filter(Article.topic_principal.isnot(None))
                  .group_by(Article.topic_principal).order_by(desc("n")).limit(10).all())
        pays = (s.query(AuteurArticle.pays, func.count(func.distinct(AuteurArticle.article_id)).label("n"))
                .filter(AuteurArticle.pays.isnot(None))
                .group_by(AuteurArticle.pays).order_by(desc("n")).limit(10).all())
        nb_articles = s.query(func.count(Article.id)).scalar()
        nb_oa = s.query(func.count(Article.id)).filter(Article.open_access.is_(True)).scalar()
        return {
            "nb_articles": nb_articles,
            "nb_auteurs": s.query(func.count(Auteur.id)).scalar(),
            "part_open_access_pct": round(100 * nb_oa / nb_articles, 1) if nb_articles else None,
            "articles_par_annee": {str(a): n for a, n in par_annee},
            "top_revues": {r: n for r, n in revues},
            "top_topics": {t: n for t, n in topics},
            "top_pays": {p: n for p, n in pays},
        }


@mcp.tool
def base_articles_les_plus_cites(depuis_annee: int = 2018, limite: int = 10) -> list[dict]:
    """Articles les plus cités de la base locale depuis une année donnée."""
    with Session() as s:
        lignes = (s.query(Article).filter(Article.annee >= depuis_annee)
                  .order_by(desc(Article.nb_citations)).limit(limite).all())
        return [{"titre": a.titre, "annee": a.annee, "citations": a.nb_citations,
                 "revue": a.revue, "doi": a.doi} for a in lignes]


# --------------------------------------------------------------------------
# 3. Interface web (http://localhost:8000/) : mêmes fonctions que les outils MCP
# --------------------------------------------------------------------------
WEB = Path(__file__).with_name("web")


def _entier(request, nom, defaut):
    try:
        return int(request.query_params.get(nom, defaut))
    except ValueError:
        return defaut


async def _repondre(fonction, *args, **kwargs):
    """Exécute une fonction-outil et renvoie son résultat en JSON (ou l'erreur lisible)."""
    try:
        resultat = fonction(*args, **kwargs)
        if hasattr(resultat, "__await__"):
            resultat = await resultat
        return JSONResponse(resultat)
    except Exception as e:  # affiché dans la page plutôt qu'une erreur 500 muette
        return JSONResponse({"erreur": f"{type(e).__name__} : {e}"}, status_code=500)


@mcp.custom_route("/", methods=["GET"])
async def page_accueil(request: Request):
    return FileResponse(WEB / "index.html")


@mcp.custom_route("/api/statistiques", methods=["GET"])
async def api_statistiques(request: Request):
    return await _repondre(base_statistiques)


@mcp.custom_route("/api/plus_cites", methods=["GET"])
async def api_plus_cites(request: Request):
    return await _repondre(base_articles_les_plus_cites,
                           _entier(request, "depuis_annee", 2018), _entier(request, "limite", 10))


@mcp.custom_route("/api/rechercher", methods=["GET"])
async def api_rechercher(request: Request):
    return await _repondre(base_rechercher, request.query_params.get("mot_cle", ""),
                           _entier(request, "limite", 10))


@mcp.custom_route("/api/veille", methods=["GET"])
async def api_veille(request: Request):
    return await _repondre(veille_articles, request.query_params.get("theme", ""),
                           _entier(request, "depuis_annee", 2022), _entier(request, "nombre", 10),
                           request.query_params.get("tri", "cited_by_count:desc"))


@mcp.custom_route("/api/outils", methods=["GET"])
async def api_outils(request: Request):
    outils = await mcp.list_tools()
    def premiere_phrase(texte):
        texte = " ".join((texte or "").split())
        return re.split(r"(?<!\bex)\.\s", texte)[0].rstrip(".") + "."  # ne coupe pas après « ex. »
    return JSONResponse([{"nom": t.name, "description": premiere_phrase(t.description)} for t in outils])


if __name__ == "__main__":
    init_db()
    if "--stdio" in sys.argv:
        mcp.run()
    else:
        mcp.run(transport="http", host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8000")))
