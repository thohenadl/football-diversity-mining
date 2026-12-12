# Repo-Struktur und Contracts

Diese Datei legt fest, was wo liegt und welche Regeln dort gelten. Die Regeln je Ordner stehen in
der README des Ordners. Neue Ordner werden hier eingetragen und bekommen eine eigene README.

## Ordner

| Ordner | Inhalt | Contract |
|---|---|---|
| [`db/`](db/README.md) | Datenbankschema (DDL, Views) | [db/README.md](db/README.md) |
| [`etl/`](etl/README.md) | Python-Skripte: Laden, Anreichern, Review, Checks | [etl/README.md](etl/README.md) |
| [`data/`](data/README.md) | Erzeugte Daten: Rohdaten, Datenbank, Logs (nicht versioniert) | [data/README.md](data/README.md) |
| [`data/review/`](data/review/README.md) | Manuell kuratierte Daten (versioniert) | [data/review/README.md](data/review/README.md) |

## Dateien im Root

| Datei | Inhalt |
|---|---|
| [README.md](README.md) | Zweck, Quellen, Befehle, bekannte Lücken |
| [ROADMAP.md](ROADMAP.md) | Ausbaustufen und offene Arbeitspakete mit Status |
| [STRUCTURE.md](STRUCTURE.md) | diese Datei: Aufbau und Contracts |
| [CLAUDE.md](CLAUDE.md) | Arbeitsanweisungen für Claude Code |
| `.gitignore` | `data/*` ist ausgeschlossen, Ausnahmen: `data/review/` und `data/README.md` |

## Globale Contracts

1. **Das Schema ist die Wahrheit.** Jede Tabelle, Spalte und View steht in `db/schema.sql`, und nirgends sonst.
2. **Die Datenbank ist reproduzierbar.** `data/football.db` lässt sich jederzeit aus `data/raw/` und
   `data/review/` neu erzeugen. Darin steht nichts, das es nur dort gibt.
3. **Handarbeit wird versioniert.** Alles, was ein Mensch oder ein Research-Lauf prüft oder korrigiert,
   liegt in `data/review/`, nie nur in der Datenbank.
4. **Jede Angabe hat eine Herkunft.** Recherchierte Werte verweisen auf eine Zeile in `source`.
5. **Geheimnisse und persönliche Kontaktdaten** stehen nie im Repo, sondern in Umgebungsvariablen (z.B. `FDM_CONTACT`).
6. **Sprache:** Doku, Kommentare und Ausgaben auf Deutsch; Code-Bezeichner auf Englisch.

## Erweitern

| Vorhaben | Wohin |
|---|---|
| neue Tabelle, Spalte oder View | `db/schema.sql`, Regeln in [db/README.md](db/README.md) |
| neue Datenquelle oder Anreicherung | neues Skript `etl/enrich_<thema>.py`, Regeln in [etl/README.md](etl/README.md) |
| neue manuell geprüfte Daten | neue CSV in `data/review/`, Regeln in [data/review/README.md](data/review/README.md) |
| neue Konsistenzprüfung | `etl/checks.py` (`ERRORS` oder `HINTS`) |
| neuer Top-Level-Ordner (z.B. `ui/`) | Ordner anlegen, `README.md` mit Contract hinein, Zeile in der Tabelle oben ergänzen |
