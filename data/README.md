# data/ – Erzeugte Daten

Zurück zu [STRUCTURE.md](../STRUCTURE.md)

## Inhalt
| Pfad | Inhalt | versioniert | erzeugt von |
|---|---|---|---|
| `raw/*.csv.gz` | Rohdaten von transfermarkt-datasets (~190 MB) | nein | `etl/download.py` |
| `football.db` | SQLite-Datenbank | nein | `etl/load.py`, `etl/enrich_*.py` |
| `*.log` | Protokolle längerer Läufe | nein | Aufrufer (Umleitung der Ausgabe) |
| [`review/`](review/README.md) | manuell kuratierte Daten | **ja** | Menschen, Research-Läufe, `suggest_*` |

## Contracts
- **Alles außer `review/` und dieser README lässt sich neu erzeugen** und ist per `.gitignore` ausgeschlossen.
  Hier landet nichts, das sich nicht wiederherstellen lässt.
- **`raw/` wird nur von `download.py` geschrieben** und nie von Hand geändert.
- **`football.db` ist ein Ergebnis und keine Quelle.** Korrekturen gehören nach `review/` oder in die Skripte,
  nie direkt in die Datenbank.
- **Logs** heißen `<skript>.log` und dürfen jederzeit gelöscht werden.

## Erweitern
- Neue erzeugte Dateien hier eintragen und mit Pfad und Erzeuger dokumentieren.
- Neue Daten, die versioniert werden müssen, gehören nach `review/` und nicht in einen neuen Ordner hier.
