# etl/ – Skripte für Laden, Anreichern, Review und Prüfen

Zurück zu [STRUCTURE.md](../STRUCTURE.md)

## Inhalt
| Datei | Aufgabe | liest | schreibt |
|---|---|---|---|
| `common.py` | Pfade, DB-Verbindung, `get_or_create`, `country` (Ländernamen-Aliase), `source`, `http_get` | – | – |
| `download.py` | Rohdaten von transfermarkt-datasets herunterladen | Web | `data/raw/` |
| `load.py` | Datenbank neu aufbauen (`--club`/`--league`, `--season`) | `data/raw/`, `data/review/` | `data/football.db` |
| `enrich_youth.py` | Jugendvereine aus Wikipedia, Länder aus Wikidata | Web, DB | `youth_career` |
| `suggest_migration.py` | Migrationsvorschläge für neue Kaderspieler anhängen | DB, `data/raw/` | `data/review/migration.csv` |
| `import_review.py` | geprüfte Zeilen (`verified=1`) importieren; `load.py` ruft es automatisch auf | `data/review/` | `migration_background` |
| `checks.py` | Konsistenzprüfungen; Exit-Code 1 bei Fehlern | DB, `data/raw/` | – |

Reihenfolge: `download` → `load` → `suggest_migration` → `enrich_youth` → `checks`

## Contracts
- **Nur die Standardbibliothek.** Neue Abhängigkeiten nur nach Absprache.
- **Alle Skripte laufen aus dem Repo-Root:** `python3 etl/<skript>.py`. Pfade kommen aus `common.py`.
- **HTTP nur über `common.http_get`.** Das sorgt für Zertifikate, User-Agent und Backoff bei 429/503.
  Externe Dienste werden mit höchstens etwa 1 Anfrage pro Sekunde angefragt. Transfermarkt wird nie direkt gescrapt.
- **Länder nur über `common.country()`.** Neue Namensvarianten kommen als Eintrag in `COUNTRY_ALIASES`;
  kanonisch sind die Transfermarkt-Namen.
- **Anlegen über `get_or_create`** mit externem Schlüssel, damit Läufe idempotent bleiben.
- **`load.py` löscht die Datenbank.** Daten aus `enrich_*` gehen dabei verloren und müssen danach neu geholt werden.
- **Anreicherungen sind fortsetzbar:** Ein `enrich_*`-Skript verarbeitet nur, was noch fehlt, und committet
  nach jedem Datensatz. Ein Abbruch verliert dann nichts.
- **Jede recherchierte Zeile bekommt eine `source`** (URL und Publisher).
- **Keine Ableitung sensibler Merkmale** wie des Migrationshintergrunds aus Name oder Aussehen. Solche Angaben
  sind nur Vorschläge in `data/review/` und kommen erst nach Prüfung in die Datenbank.

## Erweitern
- **Neue Quelle oder Anreicherung:** `enrich_<thema>.py` mit einem Docstring, der Quelle, Zieltabelle und Aufruf
  nennt. Hier in der Tabelle eintragen und den Befehl in die Root-[README](../README.md) aufnehmen.
- **Neuer Check:** in `checks.py` unter `ERRORS` (bricht ab) oder `HINTS` (nur Hinweis) eintragen.
- **Neue Review-Daten:** Vorschlags- und Importskript nach dem Muster von `suggest_migration.py` und
  `import_review.py`; Format siehe [data/review/README.md](../data/review/README.md).
