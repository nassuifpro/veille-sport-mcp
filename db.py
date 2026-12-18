"""Modèle de données et accès à la base (SQLAlchemy).

PostgreSQL est la cible recommandée (DATABASE_URL dans .env).
Sans DATABASE_URL, une base SQLite locale est utilisée pour tester rapidement.
"""
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey,
                        Integer, String, Text, create_engine)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///veille_sport.db"

engine = create_engine(DATABASE_URL, future=True)
Session = sessionmaker(bind=engine, future=True)
Base = declarative_base()


def maintenant_utc():
    """Heure UTC sans fuseau (colonnes DateTime naïves). Remplace datetime.utcnow(), déprécié en Python 3.12+."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Article(Base):
    __tablename__ = "articles"
    id = Column(String(20), primary_key=True)          # ex. W2741809807
    doi = Column(String(255))
    titre = Column(Text)
    annee = Column(Integer, index=True)
    date_publication = Column(String(10))
    type = Column(String(50))
    langue = Column(String(10))
    nb_citations = Column(Integer, index=True)
    open_access = Column(Boolean)
    statut_oa = Column(String(20))
    revue = Column(Text)
    topic_principal = Column(Text)
    sous_domaine = Column(Text)
    domaine = Column(Text)
    resume = Column(Text)
    requete = Column(String(255), index=True)          # requête de collecte d'origine
    date_collecte = Column(DateTime, default=maintenant_utc)
    # réponse API brute : JSONB sous PostgreSQL (JSON seul donnait le type json), JSON sous SQLite
    brut = Column(JSON().with_variant(JSONB(), "postgresql"))


class Auteur(Base):
    __tablename__ = "auteurs"
    id = Column(String(20), primary_key=True)          # ex. A5023888391
    nom = Column(Text)
    orcid = Column(String(255))


class AuteurArticle(Base):
    __tablename__ = "auteurs_articles"
    article_id = Column(String(20), ForeignKey("articles.id"), primary_key=True)
    auteur_id = Column(String(20), ForeignKey("auteurs.id"), primary_key=True)
    position = Column(String(10))                      # first / middle / last
    institution = Column(Text)
    pays = Column(String(5))


class MotCle(Base):
    __tablename__ = "mots_cles"
    article_id = Column(String(20), ForeignKey("articles.id"), primary_key=True)
    mot_cle = Column(String(255), primary_key=True)
    score = Column(Float)


class JournalCollecte(Base):
    __tablename__ = "journal_collecte"
    id = Column(Integer, primary_key=True, autoincrement=True)
    requete = Column(String(255))
    date = Column(DateTime, default=maintenant_utc)
    nb_resultats_api = Column(Integer)                 # meta.count renvoyé par l'API
    nb_recuperes = Column(Integer)


def init_db():
    Base.metadata.create_all(engine)
