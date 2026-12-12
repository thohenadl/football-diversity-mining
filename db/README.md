# db/ – Datenbankschema

Zurück zu [STRUCTURE.md](../STRUCTURE.md)

## Inhalt
| Datei | Inhalt |
|---|---|
| `schema.sql` | Alle Tabellen, Constraints und Views (SQLite-Dialekt) |

## Contracts
- **Einzige Quelle für die Struktur:** Tabellen, Spalten und Views stehen nur in `schema.sql`. Skripte legen keine Tabellen an.
- **Dritte Normalform:** Was sich ableiten lässt, kommt in eine View und nicht in eine Spalte. Dazu gehören
  das Spielergebnis aus Toren, die Saison eines Datums und das Ausbildungsland aus dem Jugendverein.
  Was sich nicht ableiten lässt, wird gespeichert, etwa das Elfmeterschießen oder eine Wertung am grünen Tisch.
- **Spieler und Verein eines Ereignisses** ergeben sich immer über `appearance`. Ereignistabellen speichern sie nicht noch einmal.
- **Schlüssel:** Interne IDs sind Surrogatschlüssel (`<tabelle>_id`). Externe IDs (`tm_*`) sind `UNIQUE`
  und dienen dem Abgleich beim Laden.
- **Herkunft:** Tabellen mit recherchierten Werten haben eine Spalte `source_id`, die auf `source` verweist.
- **Kompatibilität:** Nur SQL, das auch in PostgreSQL funktioniert, damit eine spätere Migration möglich bleibt.
  Ausnahme ist `GROUP_CONCAT` in den Views; das hieße dort `STRING_AGG`.
- **Kommentare:** Jede nicht selbsterklärende Spalte bekommt einen Kommentar in `schema.sql`.

## Erweitern
1. Tabelle, Spalte oder View in `schema.sql` ergänzen und prüfen: `sqlite3 :memory: < db/schema.sql`
2. Befüllung in `etl/load.py` oder einem `etl/enrich_*.py` ergänzen.
3. Bei Bedarf einen Check in `etl/checks.py` ergänzen.
4. Den Datenmodell-Abschnitt in der Root-[README](../README.md) anpassen, wenn sich das Modell ändert.

Eine Migration gibt es nicht: `load.py` baut die Datenbank bei jedem Lauf neu aus `schema.sql` auf.
