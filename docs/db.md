# `db/` – Datenbankschema

Zurück zur [Übersicht](README.md)

## Inhalt
| Datei | Inhalt |
|---|---|
| `schema.sql` | Alle Tabellen, Constraints und Views (SQLite-Dialekt): Stand für neue Datenbanken |
| `migrations/NNN_<beschreibung>.sql` | Schemaänderungen für bestehende Datenbanken, in Namensreihenfolge angewendet |

## Contracts
- **Einzige Quelle für die Struktur:** Tabellen, Spalten und Views stehen nur in `schema.sql`. Skripte legen keine Tabellen an.
- **Dritte Normalform:** Was sich ableiten lässt, kommt in eine View und nicht in eine Spalte. Dazu gehören
  das Spielergebnis aus Toren, die Saison eines Datums und das Ausbildungsland aus dem Jugendverein.
  Was sich nicht ableiten lässt, wird gespeichert, etwa das Elfmeterschießen oder eine Wertung am grünen Tisch.
- **Spieler und Verein eines Ereignisses** ergeben sich immer über `appearance`. Ereignistabellen speichern sie nicht noch einmal.
- **Schlüssel:** Interne IDs sind Surrogatschlüssel (`<tabelle>_id`). Externe IDs (`tm_*`) sind `UNIQUE`
  und dienen dem Abgleich beim Laden.
- **Zweite Quelle OpenLigaDB:** Zuordnungen in `openligadb_club`, `openligadb_match`, `openligadb_player`
  (`match_method` sagt, wie ein Torschütze zugeordnet wurde). Fehlen Ereignisse in der Quelle, steht das
  offizielle Ergebnis in `match_score` und hat in `v_match_result` Vorrang.
- **Herkunft:** Tabellen mit recherchierten Werten haben eine Spalte `source_id`, die auf `source` verweist.
- **Kompatibilität:** Nur SQL, das auch in PostgreSQL funktioniert, damit eine spätere Migration möglich bleibt.
  Ausnahme ist `GROUP_CONCAT` in den Views; das hieße dort `STRING_AGG`.
- **Kommentare:** Jede nicht selbsterklärende Spalte bekommt einen Kommentar in `schema.sql`.

- **Migrationen:** Die Datenbank wird nicht neu aufgebaut. Jede Schemaänderung kommt deshalb in beide Dateien:
  in `schema.sql` und als neue Migration. `etl/migrate.py` wendet offene Migrationen an und vermerkt sie in
  `schema_migration`; `load.py` ruft das automatisch auf. Migrationen werden nie nachträglich geändert.

## Erweitern
1. Tabelle, Spalte oder View in `schema.sql` ergänzen und prüfen: `sqlite3 :memory: < db/schema.sql`
   Dieselbe Änderung als `db/migrations/NNN_<beschreibung>.sql` anlegen (nächste freie Nummer), vorher
   `python3 etl/backup.py`, dann `python3 etl/migrate.py`.
2. Befüllung in `etl/load.py` oder einem `etl/enrich_*.py` ergänzen.
3. Bei Bedarf einen Check in `etl/checks.py` ergänzen.
4. Den Datenmodell-Abschnitt in der Root-[README](../README.md) anpassen, wenn sich das Modell ändert.

Beim Ändern einer View: In der Migration `DROP VIEW IF EXISTS ...` und danach `CREATE VIEW ...`.

## Journal-Modus
Die Datenbank läuft im WAL-Modus (`PRAGMA journal_mode=WAL`, dauerhaft in der Datei gespeichert). Lesende
Programme wie das Dashboard blockieren damit keine Schreibläufe (`load.py`, `enrich_*`). Neben
`football.db` liegen deshalb `football.db-wal` und `football.db-shm`; sie gehören zur Datenbank und dürfen
nicht einzeln gelöscht oder kopiert werden. Sicherungen nur über `etl/backup.py` (SQLite-Backup-API).
`common.connect` wartet bei Sperren bis zu 300 Sekunden.
