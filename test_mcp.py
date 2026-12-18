"""Test du serveur MCP sans agent : liste les outils et appelle trois outils métier.

Prérequis : `python mcp_server.py` lancé dans un autre terminal.
Usage : python test_mcp.py
"""
import asyncio
import json

from fastmcp import Client

URL = "http://localhost:8000/mcp"


def afficher(resultat):
    """Affiche le contenu structuré renvoyé par un outil (ou, à défaut, le texte)."""
    donnees = resultat.structured_content
    if donnees is None:
        donnees = [getattr(b, "text", str(b)) for b in resultat.content]
    print(json.dumps(donnees, ensure_ascii=False, indent=2))


async def main():
    async with Client(URL) as client:
        outils = await client.list_tools()
        print(f"=== {len(outils)} outils exposés ===")
        for o in outils:
            print(f"- {o.name} : {(o.description or '').strip().splitlines()[0][:100]}")
        assert len(outils) == 10, f"10 outils attendus, {len(outils)} trouvés"

        print('\n=== veille_articles(theme="expected goals", nombre=5) ===')
        afficher(await client.call_tool("veille_articles", {"theme": "expected goals", "nombre": 5}))

        print("\n=== base_statistiques() ===")
        afficher(await client.call_tool("base_statistiques", {}))

        print('\n=== base_rechercher(mot_cle="talent") ===')
        afficher(await client.call_tool("base_rechercher", {"mot_cle": "talent"}))


if __name__ == "__main__":
    asyncio.run(main())
