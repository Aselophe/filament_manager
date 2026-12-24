"""Connexion SQLite, schéma et valeurs initiales."""
import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
SCHEMA_VERSION = 19

# Section « version 3 » de schema.sql : tables et valeurs par défaut de la version 3, appliquées aussi par la
# migration 2 -> 3. La configuration par défaut reproduit l'installation d'avant (2 AMS de 4 places,
# 1 support externe, « Stock »).
V3_MARKER = "-- Mon installation (version 3)"
V4_MARKER = "-- Alertes de stock (version 4)"
_SCHEMA_TEXT = SCHEMA_FILE.read_text(encoding="utf-8")
MIGRATION_V3 = _SCHEMA_TEXT.split(V3_MARKER, 1)[1].split(V4_MARKER, 1)[0]
V5_MARKER = "-- Alertes de stock par couleur (version 5)"
# Section « version 4 » : alertes de stock, appliquées aussi par la migration 3 -> 4.
MIGRATION_V4 = _SCHEMA_TEXT.split(V4_MARKER, 1)[1].split(V5_MARKER, 1)[0]
V6_MARKER = "-- Emplacement Commandé (version 6)"
# Section « version 5 » : couleur facultative des alertes de matière, appliquée aussi par la migration 4 -> 5.
MIGRATION_V5 = _SCHEMA_TEXT.split(V5_MARKER, 1)[1].split(V6_MARKER, 1)[0]
V7_MARKER = "-- Index (version 7)"
# Section « version 6 » : « Commandé » illimité, appliquée aussi par la migration 5 -> 6.
MIGRATION_V6 = _SCHEMA_TEXT.split(V6_MARKER, 1)[1].split(V7_MARKER, 1)[0]
V8_MARKER = "-- Réglages par gamme (version 8)"
# Section « version 7 » : index de rapidité, appliquée aussi par la migration 6 -> 7.
MIGRATION_V7 = _SCHEMA_TEXT.split(V7_MARKER, 1)[1].split(V8_MARKER, 1)[0]
V9_MARKER = "-- Avis sur les références (version 9)"
# Section « version 8 » : fiche fabricant et réglages par gamme, appliquée aussi par la migration 7 -> 8.
MIGRATION_V8 = _SCHEMA_TEXT.split(V8_MARKER, 1)[1].split(V9_MARKER, 1)[0]
V10_MARKER = "-- Contacts et suivi (version 10)"
# Section « version 9 » : avis et avertissements, appliquée aussi par la migration 8 -> 9.
MIGRATION_V9 = _SCHEMA_TEXT.split(V9_MARKER, 1)[1].split(V10_MARKER, 1)[0]
V11_MARKER = "-- Clients (version 11)"
# Section « version 10 » : contacts des fournisseurs, lien et colis des commandes, appliquée aussi par la migration 9 -> 10.
MIGRATION_V10 = _SCHEMA_TEXT.split(V10_MARKER, 1)[1].split(V11_MARKER, 1)[0]
V12_MARKER = "-- Suivi des impressions (version 12)"
# Section « version 11 » : clients, appliquée aussi par la migration 10 -> 11.
MIGRATION_V11 = _SCHEMA_TEXT.split(V11_MARKER, 1)[1].split(V12_MARKER, 1)[0]
V13_MARKER = "-- Puces des bobines Bambu Lab (version 13)"
# Section « version 12 » : imprimantes déclarées et impressions, appliquée aussi par la migration 11 -> 12.
MIGRATION_V12 = _SCHEMA_TEXT.split(V12_MARKER, 1)[1].split(V13_MARKER, 1)[0]
# Section « version 13 » : puces des bobines, appliquée aussi par la migration 12 -> 13.
V14_MARKER = "-- Bobines à 0 g à confirmer (version 14)"
MIGRATION_V13 = _SCHEMA_TEXT.split(V13_MARKER, 1)[1].split(V14_MARKER, 1)[0]
V15_MARKER = "-- Impressions ratées (version 15)"
# Section « version 14 » : bobines à 0 g à confirmer, appliquée aussi par la migration 13 -> 14.
MIGRATION_V14 = _SCHEMA_TEXT.split(V14_MARKER, 1)[1].split(V15_MARKER, 1)[0]
V16_MARKER = "-- Résultat des impressions (version 16)"
V17_MARKER = "-- Réglages de chaque impression (version 17)"
V18_MARKER = "-- Message de fin rangé (version 18)"
V19_MARKER = "-- Notes sur les impressions et questions sans réponse (version 19)"
# Section « version 15 » : impressions ratées, appliquée aussi par la migration 14 -> 15.
MIGRATION_V15 = _SCHEMA_TEXT.split(V15_MARKER, 1)[1].split(V16_MARKER, 1)[0]
# Section « version 16 » : résultat des impressions, appliquée aussi par la migration 15 -> 16.
MIGRATION_V16 = _SCHEMA_TEXT.split(V16_MARKER, 1)[1].split(V17_MARKER, 1)[0]
# Section « version 17 » : réglages de chaque impression, appliquée aussi par la migration 16 -> 17.
MIGRATION_V17 = _SCHEMA_TEXT.split(V17_MARKER, 1)[1].split(V18_MARKER, 1)[0]
# Section « version 18 » : messages de fin rangés, appliquée aussi par la migration 17 -> 18.
MIGRATION_V18 = _SCHEMA_TEXT.split(V18_MARKER, 1)[1].split(V19_MARKER, 1)[0]
# Dernière section : notes et questions sans réponse, appliquée aussi par la migration 18 -> 19.
MIGRATION_V19 = _SCHEMA_TEXT.split(V19_MARKER, 1)[1]
# Fin de la section « version 12 » : imprimante de départ, créée aussi pour une sauvegarde qui n'en a pas (voir routers/backup).
FIRST_PRINTER = [q for q in MIGRATION_V12.split("-- Imprimante de départ", 1)[1].split("\n", 1)[1].split(";") if q.strip()]


def connect(data_dir: Path) -> sqlite3.Connection:
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    # Une connexion par requête, utilisée par un seul fil à la fois, mais FastAPI peut ouvrir
    # la dépendance et exécuter la route dans deux fils différents du pool.
    conn = sqlite3.connect(data_dir / "filaments.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        # executescript valide toute transaction en cours ; le schéma et la
        # version sont appliqués ensemble pour rester atomiques.
        conn.executescript(
            "BEGIN;\n" + SCHEMA_FILE.read_text(encoding="utf-8")
            + f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
        )
        return conn
    if version == 1:
        # 1 -> 2 : drapeau « translucide » sur les références ; aucune ligne modifiée.
        conn.executescript(
            "BEGIN;\n"
            "ALTER TABLE filaments ADD COLUMN translucent INTEGER NOT NULL DEFAULT 0"
            " CHECK (translucent IN (0,1));\n"
            "PRAGMA user_version = 2;\nCOMMIT;"
        )
        version = 2
    if version == 2:
        # 2 -> 3 : AMS, supports externes et emplacements de stock configurables ; aucune bobine modifiée
        # (les codes d'emplacement existants restent valides avec la configuration par défaut).
        conn.executescript(
            "BEGIN;\n" + MIGRATION_V3
            + "DROP INDEX spools_one_per_location;\n"
            "CREATE UNIQUE INDEX spools_one_per_location ON spools(location)"
            " WHERE location <> 'STOCK' AND location NOT LIKE 'STO-%';\n"
            "PRAGMA user_version = 3;\nCOMMIT;"
        )
        version = 3
    if version == 3:
        # 3 -> 4 : alertes de stock (table vide) ; aucune ligne existante modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V4 + "PRAGMA user_version = 4;\nCOMMIT;")
        version = 4
    if version == 4:
        # 4 -> 5 : couleur facultative des alertes de matière (vide pour les alertes existantes).
        conn.executescript("BEGIN;\n" + MIGRATION_V5 + "PRAGMA user_version = 5;\nCOMMIT;")
        version = 5
    if version == 5:
        # 5 -> 6 : emplacement « Commandé » sans limite de bobines ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V6 + "PRAGMA user_version = 6;\nCOMMIT;")
        version = 6
    if version == 6:
        # 6 -> 7 : index (relevés, photos et bobines d'une commande) ; bobines terminées remises en STOCK.
        conn.executescript("BEGIN;\n" + MIGRATION_V7 + "PRAGMA user_version = 7;\nCOMMIT;")
        version = 7
    if version == 7:
        # 7 -> 8 : fiche fabricant et réglages par gamme (tables vides) ; réglages existants gardés comme
        # valeurs de la couleur, deux colonnes ajoutées (ratio de débit, débit volumétrique max).
        conn.executescript("BEGIN;\n" + MIGRATION_V8 + "PRAGMA user_version = 8;\nCOMMIT;")
        version = 8
    if version == 8:
        # 8 -> 9 : avis sur les références (sans note, sans commentaire, statut « ok ») ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V9 + "PRAGMA user_version = 9;\nCOMMIT;")
        version = 9
    if version == 9:
        # 9 -> 10 : contacts des fournisseurs, lien et colis des commandes (vides) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V10 + "PRAGMA user_version = 10;\nCOMMIT;")
        version = 10
    if version == 10:
        # 10 -> 11 : clients (table vide), client d'une vente (vide pour les ventes existantes).
        conn.executescript("BEGIN;\n" + MIGRATION_V11 + "PRAGMA user_version = 11;\nCOMMIT;")
        version = 11
    if version == 11:
        # 11 -> 12 : une imprimante de départ avec les places déclarées, impressions (vides) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V12 + "PRAGMA user_version = 12;\nCOMMIT;")
        version = 12
    if version == 12:
        # 12 -> 13 : puces des bobines Bambu Lab (table vide) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V13 + "PRAGMA user_version = 13;\nCOMMIT;")
        version = 13
    if version == 13:
        # 13 -> 14 : bobines à 0 g à confirmer (tables vides : celles déjà à 0 g restent terminées) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V14 + "PRAGMA user_version = 14;\nCOMMIT;")
        version = 14
    if version == 14:
        # 14 -> 15 : impressions terminées marquées ratées (table vide) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V15 + "PRAGMA user_version = 15;\nCOMMIT;")
        version = 15
    if version == 15:
        # 15 -> 16 : d'autres résultats que « ratée » ; celles marquées ratées le restent.
        conn.executescript("BEGIN;\n" + MIGRATION_V16 + "PRAGMA user_version = 16;\nCOMMIT;")
        version = 16
    if version == 16:
        # 16 -> 17 : réglages de chaque impression (tables vides) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V17 + "PRAGMA user_version = 17;\nCOMMIT;")
        version = 17
    if version == 17:
        # 17 -> 18 : messages de fin rangés (table vide) ; aucune ligne modifiée.
        conn.executescript("BEGIN;\n" + MIGRATION_V18 + "PRAGMA user_version = 18;\nCOMMIT;")
        version = 18
    if version == 18:
        # 18 -> 19 : notes et questions sans réponse (tables vides) ; les résultats déjà comptés ne changent pas.
        conn.executescript("BEGIN;\n" + MIGRATION_V19 + "PRAGMA user_version = 19;\nCOMMIT;")
    return conn


def get_db(request: Request):
    """Dépendance FastAPI : une connexion par requête.

    À utiliser via l'alias `DB` (portée « function ») : la transaction est validée
    avant l'envoi de la réponse, et un échec de validation produit une erreur."""
    conn = connect(request.app.state.data_dir)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Portée « function » : le code après `yield` (commit) s'exécute à la fin de la route,
# avant l'envoi de la réponse. Avec la portée par défaut (« request »), le commit aurait
# lieu après l'envoi : un client pourrait relire des données périmées, et un échec du
# commit après un 200 passerait inaperçu.
DB = Annotated[sqlite3.Connection, Depends(get_db, scope="function")]
