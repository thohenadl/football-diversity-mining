# Repo-Struktur und Contracts

Diese Datei legt fest, was wo liegt und welche Regeln dort gelten. Die Regeln je Ordner stehen in
einer eigenen Datei in `docs/`. Neue Ordner werden hier eingetragen und bekommen eine eigene Datei `docs/<ordner>.md`.

## Ordner

| Ordner | Inhalt | Contract |
|---|---|---|
| `db/` | Datenbankschema (DDL, Views) | [db.md](db.md) |
| `etl/` | Python-Skripte: Laden, Anreichern, Review, Checks | [etl.md](etl.md) |
| `data/` | Erzeugte Daten: Rohdaten, Datenbank, Logs (nicht versioniert) | [data.md](data.md) |
| `data/review/` | Manuell kuratierte Daten (versioniert) | [data-review.md](data-review.md) |
| `dashboard/` | Lokale Browser-App zur Auswertung (Node, Vite, React) | [dashboard.md](dashboard.md) |
| `docs/` | Projektdoku: diese Datei und eine Datei je Ordner | diese Datei |

## Dateien im Root

| Datei | Inhalt |
|---|---|
| [README.md](../README.md) | Zweck, Quellen, Befehle, bekannte Lücken |
| [ROADMAP.md](../ROADMAP.md) | Ausbaustufen und offene Arbeitspakete mit Status |
| [CLAUDE.md](../CLAUDE.md) | Arbeitsanweisungen für Claude Code |
| `.gitignore` | `data/*` ist ausgeschlossen, Ausnahme: `data/review/` |

## Globale Contracts

1. **Das Schema ist die Wahrheit.** Jede Tabelle, Spalte und View steht in `db/schema.sql`, und nirgends sonst.
2. **Die Datenbank ist dauerhaft und wächst inkrementell.** `data/football.db` wird nie gelöscht. Was einmal
   geladen oder recherchiert ist (Spiele, Spieler, Jugendvereine), bleibt bestehen und wird nicht erneut
   geholt. Neue Läufe ergänzen nur, was fehlt. Weil die Datenbank damit Daten enthält, die es nur dort gibt,
   wird sie mit `etl/backup.py` gesichert.
3. **Handarbeit wird versioniert.** Alles, was ein Mensch oder ein Research-Lauf prüft oder korrigiert,
   liegt in `data/review/`, nie nur in der Datenbank.
4. **Jede Angabe hat eine Herkunft.** Recherchierte Werte verweisen auf eine Zeile in `source`.
5. **Geheimnisse und persönliche Kontaktdaten** stehen nie im Repo, sondern in Umgebungsvariablen (z.B. `FDM_CONTACT`).
6. **Sprache:** Doku, Kommentare und Ausgaben auf Deutsch; Code-Bezeichner auf Englisch.
7. **Doku nur in `docs/`.** In den Arbeitsordnern liegen keine README-Dateien; Ausnahmen sind README, ROADMAP und CLAUDE.md im Root.

## Erweitern

| Vorhaben | Wohin |
|---|---|
| neue Tabelle, Spalte oder View | `db/schema.sql` **und** Migration in `db/migrations/`, Regeln in [db.md](db.md) |
| neue Datenquelle oder Anreicherung | neues Skript `etl/enrich_<thema>.py`, Regeln in [etl.md](etl.md) |
| neue manuell geprüfte Daten | neue CSV in `data/review/`, Regeln in [data-review.md](data-review.md) |
| neue Konsistenzprüfung | `etl/checks.py` (`ERRORS` oder `HINTS`) |
| neuer Top-Level-Ordner (z.B. `ui/`) | Ordner anlegen, Contract als `docs/<ordner>.md` schreiben, Zeile in der Tabelle oben ergänzen |
