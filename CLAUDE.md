# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Projektsprache ist Deutsch (Doku, Kommentare, Ausgaben). **Vor Änderungen [docs/README.md](docs/README.md)
und die Datei des betroffenen Ordners in `docs/` lesen**: Dort steht verbindlich, was wohin gehört. Doku liegt nur
in `docs/`. Befehle, Quellen und bekannte Lücken stehen in
[README.md](README.md), die Ausbaustufen in [ROADMAP.md](ROADMAP.md).

## Befehle
```bash
python3 etl/backup.py && python3 etl/load.py --league L1 --league IT1 --season 2024 && python3 etl/checks.py
```
Es gibt keine Test-Suite. `etl/checks.py` ist der Abnahmetest: Er muss mit Exit-Code 0 enden. Ad-hoc-Abfragen
laufen über `sqlite3 data/football.db`.

## Architektur und Konventionen
- **Das Schema [db/schema.sql](db/schema.sql) ist die einzige Wahrheit.** Es muss in 3NF bleiben: Abgeleitetes
  (Ergebnis, Saison eines Datums, Ausbildungsland) gehört in Views, nicht in Spalten. Spieler und Verein eines
  Ereignisses ergeben sich immer über `appearance`, nie über eigene Spalten in `match_event` oder `substitution`.
- **Die Datenbank ist dauerhaft und wird nie gelöscht.** `load.py` ergänzt inkrementell, `enrich_*` recherchiert
  nur Fehlendes. Schemaänderungen immer in `schema.sql` und als Migration in `db/migrations/`. Vor riskanten
  Schritten `python3 etl/backup.py`. Kuratiertes liegt in `data/review/*.csv` (`import_review.run`).
- **Externe IDs** (`tm_club_id`, `tm_player_id`, `tm_game_id`, `competition.tm_code`) dienen als natürliche
  Schlüssel für Upserts über `common.get_or_create`. Interne IDs sind Surrogatschlüssel.
- **Herkunft belegen:** Jede recherchierte Angabe bekommt eine `source`-Zeile.
- **Ausbaustufen ohne Codeänderung:** `--club` und `--league` sind mehrfach angebbar. Fokus-Vereine bestimmen
  `squad_membership`, und nur deren Kader wird angereichert (Jugendvereine, Migration).
- Nur die Python-Standardbibliothek, kein pandas. HTTP läuft über `common.http_get`: Systemzertifikate wegen
  python.org-Python auf macOS, Backoff bei 429.

## Regeln für die Daten
- Transfermarkt nicht scrapen (AGB). Grundlage ist transfermarkt-datasets (CC0).
- Migrationshintergrund nach Destatis-Definition, relativ zum Land des Vereins. Landesteile des Vereinigten
  Königreichs (England, Scotland, Wales, Northern Ireland) sowie britische Überseegebiete und Kronbesitzungen gelten untereinander als Inland, Irland nicht; ebenso Frankreich und seine Überseedepartements. Nur öffentlich belegte
  Angaben, nie aus Name oder Aussehen abgeleitet. Importiert werden nur manuell geprüfte Zeilen
  (`verified=1`) mit Quelle.
- Ins Repo kommen keine persönlichen Kontaktdaten; die Wikimedia-Kontaktangabe kommt aus `FDM_CONTACT`.
