"""Gemeinsame Hilfsfunktionen: Pfade, DB-Verbindung, Lookups mit Anlage bei Bedarf."""
import csv
import os
import time
import urllib.error
import gzip
import sqlite3
import ssl
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
REVIEW = ROOT / "data" / "review"
DB_PATH = Path(os.environ.get("FDM_DB", ROOT / "data" / "football.db"))  # FDM_DB z.B. für Tests an einer Kopie
SCHEMA = ROOT / "db" / "schema.sql"

DATASET_BASE = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data"
DATASET_HOME = "https://github.com/dcaribou/transfermarkt-datasets"
# Wikimedia verlangt eine Kontaktangabe im User-Agent: optional per FDM_CONTACT setzen
USER_AGENT = "football-diversity-mining/0.1 (research" + (
    f"; {os.environ['FDM_CONTACT']})" if os.environ.get("FDM_CONTACT") else ")")
# python.org-Python auf macOS hat keinen eigenen CA-Store -> Systemzertifikate nutzen
_CAFILE = "/etc/ssl/cert.pem"
SSL_CTX = ssl.create_default_context(cafile=_CAFILE if Path(_CAFILE).exists() else None)


def http_get(url, timeout=60, retries=6):
    """GET mit Backoff bei HTTP 429/502/503/504 (Retry-After wird beachtet)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or attempt == retries - 1:
                raise
            time.sleep(max(float(e.headers.get("Retry-After") or 0), 2 ** attempt * 2))


def read_csv(name):
    with gzip.open(RAW / f"{name}.csv.gz", "rt", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def connect(path=DB_PATH):
    con = sqlite3.connect(path, timeout=300)  # parallele Läufe (Laden, Anreicherung) warten statt abzubrechen
    con.execute("PRAGMA foreign_keys = ON")
    return con


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_or_create(con, table, key_cols, extra=None):
    """Sucht eine Zeile über key_cols (dict); legt sie mit extra-Spalten an, falls nicht vorhanden.
    Bestehende Zeilen werden mit nicht-leeren extra-Werten ergänzt, wenn dort NULL steht."""
    extra = extra or {}
    pk = {"country": "country_id", "club": "club_id", "season": "season_id",
          "competition_type": "competition_type_id", "competition": "competition_id",
          "position": "position_id", "player": "player_id", "source": "source_id",
          "event_type": "event_type_id"}[table]
    where = " AND ".join(f"{k} = ?" for k in key_cols)
    row = con.execute(f"SELECT {pk} FROM {table} WHERE {where}", list(key_cols.values())).fetchone()
    if row:
        for k, v in extra.items():
            if v not in (None, ""):
                con.execute(f"UPDATE {table} SET {k} = ? WHERE {pk} = ? AND {k} IS NULL", (v, row[0]))
        return row[0]
    cols = {**key_cols, **{k: v for k, v in extra.items() if v not in (None, "")}}
    cur = con.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        list(cols.values()))
    return cur.lastrowid


# Kanonisch sind die Transfermarkt-Namen; Varianten anderer Quellen (v.a. Wikidata) werden abgebildet.
# Historische Staaten (UdSSR, CSSR, DDR, Jugoslawien) bleiben bewusst erhalten.
COUNTRY_ALIASES = {
    "Macedonia": "North Macedonia",
    "South Korea": "Korea, South", "Republic of Korea": "Korea, South",
    "Ivory Coast": "Cote d'Ivoire", "Côte d'Ivoire": "Cote d'Ivoire",
    "Bosnia and Herzegovina": "Bosnia-Herzegovina",
    "Czechia": "Czech Republic",
    "Turkey": "Türkiye",
    "Democratic Republic of the Congo": "DR Congo",
    "Kingdom of the Netherlands": "Netherlands",
    "Kingdom of Denmark": "Denmark",
    "Republic of Ireland": "Ireland",
    "United States of America": "United States",
    "People's Republic of China": "China",
    "Gambia": "The Gambia",
    "Cape Verde": "Cape Verde", "Cabo Verde": "Cape Verde",
    "Curaçao": "Curacao",
}


# Historische Staaten (Transfermarkt-Namen): Für Auswertungen braucht der Spieler birth_country_today
HISTORICAL_STATES = {"UdSSR", "CSSR", "Jugoslawien (SFR)", "Yugoslavia (Republic)", "East Germany (GDR)",
                     "Serbia and Montenegro"}


# Landesteile eines Staates gelten untereinander als Inland (Regel für den Migrationshintergrund, Destatis
# stellt auf die Staatsangehörigkeit ab): England, Scotland, Wales und Northern Ireland sind das Vereinigte
# Königreich mit britischer Staatsangehörigkeit. Irland ist eigener Staat und bleibt Ausland.
# Britische Überseegebiete und Kronbesitzungen (Gibraltar, Montserrat, Guernsey, Isle of Man …) zählen
# ebenfalls als Inland (Festlegung des Projekts, Stufe 3).
# Ebenso sind die französischen Überseedepartements Teil Frankreichs (französische Staatsangehörigkeit).
UK_NATIONS = {"England", "Scotland", "Wales", "Northern Ireland", "United Kingdom",
              "Gibraltar", "Montserrat", "Guernsey", "Jersey", "Isle of Man", "Bermuda", "Cayman Islands",
              "British Virgin Islands", "Anguilla", "Turks and Caicos Islands", "Falkland Islands",
              "Saint Helena", "Pitcairn Islands", "British Indian Ocean Territory"}
FRANCE_PARTS = {"France", "Guadeloupe", "Martinique", "French Guiana", "Réunion", "Reunion", "Mayotte"}
STATES = (UK_NATIONS, FRANCE_PARTS)


def scope_args(ap):
    """Gemeinsame Optionen der Anreicherungsskripte: Umfang der Spieler."""
    ap.add_argument("--all-seasons", action="store_true",
                    help="alle geladenen Saisons (squad_membership) statt nur aktueller Kader")
    ap.add_argument("--country", help="nur Kader von Vereinen dieses Landes, z.B. Italy")
    return ap


def scope_sql(a):
    """FROM-Quelle und Länderfilter für scope_args. Liefert (Tabelle, Bedingung, Parameter);
    die Bedingung nutzt den Alias sm für die Kadertabelle."""
    src = "squad_membership" if a.all_seasons else "v_current_squad"
    if not a.country:
        return src, "", ()
    return (src, " AND sm.club_id IN (SELECT club_id FROM club JOIN country USING (country_id) WHERE country.name = ?)",
            (a.country,))


def same_state(a, b):
    """True, wenn a und b derselbe Staat sind (Landesteile des Vereinigten Königreichs, Frankreich mit Übersee)."""
    return a == b or any(a in s and b in s for s in STATES)


def country(con, name):
    if not name:
        return None
    return get_or_create(con, "country", {"name": COUNTRY_ALIASES.get(name, name)})


def source(con, url, publisher):
    return get_or_create(con, "source", {"url": url}, {"publisher": publisher, "retrieved_at": now()})
