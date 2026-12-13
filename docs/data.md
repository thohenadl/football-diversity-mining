# `data/` – Erzeugte Daten

Zurück zur [Übersicht](README.md)

## Inhalt
| Pfad | Inhalt | versioniert | erzeugt von |
|---|---|---|---|
| `raw/*.csv.gz` | Rohdaten von transfermarkt-datasets (~190 MB) | nein | `etl/download.py` |
| `football.db` | SQLite-Datenbank | nein | `etl/load.py`, `etl/enrich_*.py` |
| `cache/youth.json` | Wikipedia-Ergebnisse der Jugendvereine je `tm_player_id` | nein | `etl/enrich_youth.py` |
| `*.log` | Protokolle längerer Läufe | nein | Aufrufer (Umleitung der Ausgabe) |
| `review/` ([Contract](data-review.md)) | manuell kuratierte Daten | **ja** | Menschen, Research-Läufe, `suggest_*` |

## Contracts
- **Alles außer `review/` lässt sich neu erzeugen** und ist per `.gitignore` ausgeschlossen.
  Hier landet nichts, das sich nicht wiederherstellen lässt.
- **`raw/` wird nur von `download.py` geschrieben** und nie von Hand geändert.
- **`football.db` ist ein Ergebnis und keine Quelle.** Korrekturen gehören nach `review/` oder in die Skripte,
  nie direkt in die Datenbank.
- **`cache/`** spart Web-Anfragen nach einem Neuaufbau. Er darf gelöscht werden; die Daten werden dann neu
  recherchiert, was bei der Wikipedia-Drosselung Stunden dauert.
- **Logs** heißen `<skript>.log` und dürfen jederzeit gelöscht werden.

## Erweitern
- Neue erzeugte Dateien hier eintragen und mit Pfad und Erzeuger dokumentieren.
- Neue Daten, die versioniert werden müssen, gehören nach `review/` und nicht in einen neuen Ordner hier.
