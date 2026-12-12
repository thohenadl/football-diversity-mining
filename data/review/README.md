# data/review/ – Manuell kuratierte Daten

Zurück zu [STRUCTURE.md](../../STRUCTURE.md) · [data/](../README.md)

## Inhalt
| Datei | Inhalt | Import |
|---|---|---|
| `migration.csv` | Migrationshintergrund je Spieler und Bezugsland (Destatis-Definition) | `etl/import_review.py`, automatisch bei `load.py` |

### `migration.csv`
| Spalte | Bedeutung |
|---|---|
| `tm_player_id`, `player_name` | Spieler (Abgleich über die ID, der Name dient nur der Lesbarkeit) |
| `reference_country` | Bezugsland = Land des Vereins |
| `origin_country` | Herkunftsland; bei `none` gleich dem Bezugsland |
| `basis` | `self` = selbst zugewandert (Geburtsland), `parent` = Herkunft der Eltern, `none` = kein Hintergrund |
| `description` | kurze, belegte Begründung auf Deutsch |
| `source_url` | Beleg, z.B. ein Wikipedia-Artikel |
| `verified` | `1` = geprüft; nur diese Zeilen werden importiert |

## Contracts
- **Diese Dateien sind die Quelle, die Datenbank ist die Kopie.** Korrekturen immer hier.
- **Format:** UTF-8-CSV mit Kopfzeile. Ländernamen kanonisch wie in `etl/common.py`
  (z.B. `Cote d'Ivoire`, `Bosnia-Herzegovina`).
- **Eine Zeile je Spieler, Bezugsland und Herkunftsland.** Mehrere Zeilen pro Spieler sind erlaubt, zum Beispiel
  `self` mit Geburtsland und `parent` mit der Herkunft der Eltern.
- **`verified=1` nur mit Beleg:** `source_url` muss die Aussage in `description` stützen.
  Unbelegtes wie Wissen aus dem Gedächtnis oder ein Hinweis aus einem Review bleibt `verified=0` und wird in
  `description` als „PRÜFEN“ markiert.
- **Keine Ableitung aus Name oder Aussehen.**
- **Vorschlagsskripte hängen nur an** und überschreiben nie bestehende Zeilen.
- **Research-Läufe** (z.B. mit Claude Fable) ändern Zeilen hier und begründen jede Änderung in `description`.

## Erweitern
Neue Review-Datei: `<thema>.csv`, hier mit Spaltentabelle dokumentieren, Import nach dem Muster von
`etl/import_review.py` (nur `verified=1`) und in `load.py` einbinden.
