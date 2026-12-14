# `etl/` – Skripte für Laden, Anreichern, Review und Prüfen

Zurück zur [Übersicht](README.md)

## Inhalt
| Datei | Aufgabe | liest | schreibt |
|---|---|---|---|
| `migrate.py` | Schema anlegen bzw. offene Migrationen anwenden (ruft `load.py` automatisch auf) | `db/` | DB-Schema |
| `backup.py` | konsistente Sicherung nach `data/backup/`, behält die letzten 10 | DB | `data/backup/` |
| `common.py` | Pfade (`FDM_DB` überschreibt den DB-Pfad), DB-Verbindung, `get_or_create`, `country` (Ländernamen-Aliase), `source`, `http_get` | – | – |
| `download.py` | Rohdaten von transfermarkt-datasets herunterladen | Web | `data/raw/` |
| `load.py` | Datenbank inkrementell ergänzen (`--club`/`--league`, `--season`) | `data/raw/`, `data/review/` | `data/football.db` |
| `load_openligadb.py` | Bundesliga vor 2012/13 aus OpenLigaDB (`--season`), Spielerabgleich über Saison + Nachname | Web, `data/raw/` | DB, `data/raw/openligadb/` |
| `enrich_youth.py` | Jugendvereine aus Wikipedia, Länder aus Wikidata; Artikel über Transfermarkt-ID (Wikidata P2446 → enwiki), Texte in Paketen zu 50; nur Spieler ohne Einträge; Fehltreffer in `data/cache/youth_miss.json` (`--retry-misses`), Namenssuche nur mit `--name-search`; Vereinsländer dauerhaft in `data/cache/club_country.json` (Arbeitscache, darf gelöscht werden) | Web, DB, Cache | `youth_career` |
| `enrich_wikidata.py` | Sammelabfrage Wikidata (über Transfermarkt-ID P2446): Geburtsort, Staatsbürgerschaften, Eltern-Staatsbürgerschaften; nur Recherchehilfe (`--country`) | DB, Web | `data/review/wikidata_birth.csv` |
| `suggest_migration.py` | Migrationsvorschläge für neue Kaderspieler anhängen | DB, `data/raw/` | `data/review/migration.csv` |
| `import_review.py` | geprüfte Zeilen (`verified=1`) importieren; `load.py` ruft es automatisch auf | `data/review/` | `migration_background` |
| `checks.py` | Konsistenzprüfungen; Exit-Code 1 bei Fehlern | DB, `data/raw/` | – |

Reihenfolge: `backup` → `download` → `load` → `suggest_migration` → `enrich_youth` → `backup` → `checks`

## Contracts
- **Nur die Standardbibliothek.** Neue Abhängigkeiten nur nach Absprache.
- **Alle Skripte laufen aus dem Repo-Root:** `python3 etl/<skript>.py`. Pfade kommen aus `common.py`.
- **HTTP nur über `common.http_get`.** Das sorgt für Zertifikate, User-Agent und Backoff bei 429/503.
  Externe Dienste werden mit höchstens etwa 1 Anfrage pro Sekunde angefragt. Transfermarkt wird nie direkt gescrapt.
- **Länder nur über `common.country()`.** Neue Namensvarianten kommen als Eintrag in `COUNTRY_ALIASES`;
  kanonisch sind die Transfermarkt-Namen.
- **Anlegen über `get_or_create`** mit externem Schlüssel, damit Läufe idempotent bleiben.
- **Inkrementell, nie löschen:** Kein Skript löscht die Datenbank oder vorhandene Daten aus Quellen.
  `load.py` überspringt vorhandene Spiele (`tm_game_id`) samt Aufstellung und Ereignissen und ergänzt bei
  bestehenden Zeilen nur leere Felder. Ligen und Vereine können einzeln nachgeladen werden.
- **Recherche nur für den aktuellen Kader:** `enrich_*` und `suggest_migration.py` arbeiten auf `v_current_squad`
  (jüngste geladene Saison je Land), nicht auf allen historischen Kadern. Ausnahme per Option:
  `--all-seasons` nimmt alle geladenen Saisons (`squad_membership`), `--country` schränkt auf die Vereine
  eines Landes ein, z.B. `python3 etl/suggest_migration.py --all-seasons --country Italy` (so für die
  Serie A seit 2012/13 angewendet).
- **Was recherchiert ist, wird nicht erneut recherchiert:** `enrich_*`-Skripte verarbeiten nur Datensätze
  ohne Ergebnis.
- **Ausnahme Review-Daten:** `import_review.py` ersetzt `migration_background` vollständig aus `data/review/`,
  weil dort die Quelle liegt.
- **Nicht parallel schreiben:** `load.py` nicht laufen lassen, während ein `enrich_*`-Lauf schreibt (SQLite-Sperre).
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
  `import_review.py`; Format siehe [data-review.md](data-review.md).
