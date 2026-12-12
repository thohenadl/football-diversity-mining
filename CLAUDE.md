# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Projektsprache ist Deutsch (Doku, Kommentare, Ausgaben). **Vor Änderungen [STRUCTURE.md](STRUCTURE.md) und die README des
betroffenen Ordners lesen**: Dort steht verbindlich, was wohin gehört. Neue Ordner bekommen eine README und einen Eintrag in STRUCTURE.md. Befehle, Quellen und bekannte Lücken stehen in
[README.md](README.md), die Ausbaustufen in [ROADMAP.md](ROADMAP.md).

## Befehle
```bash
python3 etl/download.py && python3 etl/load.py --club 27 --season 2024 && python3 etl/checks.py
```
Es gibt keine Test-Suite. `etl/checks.py` ist der Abnahmetest: Er muss mit Exit-Code 0 enden. Ad-hoc-Abfragen
laufen über `sqlite3 data/football.db`.

## Architektur und Konventionen
- **Das Schema [db/schema.sql](db/schema.sql) ist die einzige Wahrheit.** Es muss in 3NF bleiben: Abgeleitetes
  (Ergebnis, Saison eines Datums, Ausbildungsland) gehört in Views, nicht in Spalten. Spieler und Verein eines
  Ereignisses ergeben sich immer über `appearance`, nie über eigene Spalten in `match_event` oder `substitution`.
- **`load.py` baut die Datenbank bei jedem Lauf neu auf** (löscht `data/football.db`). Was manuell kuratiert wird,
  lebt deshalb außerhalb der Datenbank in `data/review/*.csv` und wird beim Laden wieder eingespielt
  (`import_review.run`). Daten aus Web-Anreicherung (`enrich_youth.py`) müssen nach jedem Load neu geholt werden.
- **Externe IDs** (`tm_club_id`, `tm_player_id`, `tm_game_id`, `competition.tm_code`) dienen als natürliche
  Schlüssel für Upserts über `common.get_or_create`. Interne IDs sind Surrogatschlüssel.
- **Herkunft belegen:** Jede recherchierte Angabe bekommt eine `source`-Zeile.
- **Ausbaustufen ohne Codeänderung:** `--club` und `--league` sind mehrfach angebbar. Fokus-Vereine bestimmen
  `squad_membership`, und nur deren Kader wird angereichert (Jugendvereine, Migration).
- Nur die Python-Standardbibliothek, kein pandas. HTTP läuft über `common.http_get`: Systemzertifikate wegen
  python.org-Python auf macOS, Backoff bei 429.

## Regeln für die Daten
- Transfermarkt nicht scrapen (AGB). Grundlage ist transfermarkt-datasets (CC0).
- Migrationshintergrund nach Destatis-Definition, relativ zum Land des Vereins. Nur öffentlich belegte
  Angaben, nie aus Name oder Aussehen abgeleitet. Importiert werden nur manuell geprüfte Zeilen
  (`verified=1`) mit Quelle.
- Ins Repo kommen keine persönlichen Kontaktdaten; die Wikimedia-Kontaktangabe kommt aus `FDM_CONTACT`.
