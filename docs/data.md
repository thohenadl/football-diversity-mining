# `data/` – Erzeugte Daten

Zurück zur [Übersicht](README.md)

## Inhalt
| Pfad | Inhalt | versioniert | erzeugt von |
|---|---|---|---|
| `raw/*.csv.gz` | Rohdaten von transfermarkt-datasets (~190 MB) | nein | `etl/download.py` |
| `football.db` | SQLite-Datenbank, dauerhaft und inkrementell | nein | `etl/load.py`, `etl/enrich_*.py` |
| `backup/football-*.db` | Sicherungen der Datenbank (die letzten 10) | nein | `etl/backup.py` |
| `*.log` | Protokolle längerer Läufe | nein | Aufrufer (Umleitung der Ausgabe) |
| `review/` ([Contract](data-review.md)) | manuell kuratierte Daten | **ja** | Menschen, Research-Läufe, `suggest_*` |

## Contracts
- **`football.db` ist nicht neu erzeugbar**, denn sie enthält Recherchen wie die Jugendvereine. Sie wird nie
  gelöscht, sondern mit `etl/backup.py` gesichert. Sicherungen zusätzlich außerhalb des Rechners ablegen.
- **`raw/` lässt sich jederzeit neu laden**, `review/` ist versioniert.
- **`raw/` wird nur von `download.py` geschrieben** und nie von Hand geändert.
- **Korrekturen nicht direkt in der Datenbank:** Sie gehören nach `review/` oder in die Skripte, damit sie
  nachvollziehbar bleiben.
- **Logs** heißen `<skript>.log` und dürfen jederzeit gelöscht werden.

## Erweitern
- Neue erzeugte Dateien hier eintragen und mit Pfad und Erzeuger dokumentieren.
- Neue Daten, die versioniert werden müssen, gehören nach `review/` und nicht in einen neuen Ordner hier.
