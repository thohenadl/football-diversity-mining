# Football Diversity Mining

Normalisierte Datenbank (3NF, SQLite) mit allen Pflichtspielen eines Vereins pro Saison:
Aufstellungen, Positionen, Wechsel, Tore, Karten und Assists. Dazu Spielerdaten mit
Migrationshintergrund, Marktwertverlauf über die gesamte Karriere und Jugendvereine.

**Stand:** Stufe 2, alle Bundesliga-Vereine 2024/25. Ausbaustufen stehen in [ROADMAP.md](ROADMAP.md),
Aufbau und Regeln des Repos in [docs/](docs/README.md).

## Quellen
| Daten | Quelle |
|---|---|
| Spiele, Aufstellungen, Ereignisse, Spieler, Marktwerte | [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (CC0, wöchentlich aktualisiert). Transfermarkt selbst wird nicht gescrapt. |
| Bundesliga 2006/07–2011/12 | [OpenLigaDB](https://www.openligadb.de) (frei, API): Spiele, Ergebnisse, ab 2009/10 Torschützen; keine Aufstellungen |
| Jugendvereine | englische Wikipedia (Infobox) |
| Land der Jugendvereine | Wikidata (P17) |
| Migrationshintergrund | Vorschläge aus den Strukturdaten, jede Zeile manuell geprüft und mit Quelle belegt |

Jede recherchierte Angabe verweist auf einen Eintrag in der Tabelle `source`.

## Setup und Befehle
Python ≥ 3.10, nur Standardbibliothek. Die Befehle laufen im Repo-Root.

```bash
python3 etl/backup.py                           # Datenbank sichern (data/backup/)
python3 etl/download.py                         # Rohdaten nach data/raw/ (~190 MB)
python3 etl/load.py --league L1 --league IT1 --season 2024   # ergänzt data/football.db inkrementell
python3 etl/load_openligadb.py --season 2006 --season 2007   # Bundesliga vor 2012/13
python3 etl/enrich_wikidata.py --country Italy  # Geburtsdaten aus Wikidata -> data/review/wikidata_birth.csv
python3 etl/enrich_youth.py                     # Jugendvereine (Wikipedia, gedrosselt, ~10–20 min)
python3 etl/suggest_migration.py                # Vorschläge -> data/review/migration.csv
#   ... CSV prüfen, ergänzen, verified=1 setzen ...
python3 etl/import_review.py                    # geprüfte Einträge importieren
python3 etl/checks.py                           # Konsistenzchecks, Exit-Code 1 bei Fehlern
```

**Dashboard** (lokal im Browser, Node ≥ 22.5): `./dashboard/start.sh` im Terminal oder Doppelklick auf
`dashboard/Dashboard.command`. Die App öffnet den Browser und beendet sich, sobald der Tab
geschlossen ist. Details in [docs/dashboard.md](docs/dashboard.md).

Die Datenbank ist dauerhaft: `load.py` ergänzt nur neue Spiele, Spieler und Marktwerte, und
`enrich_youth.py` recherchiert nur Spieler ohne Jugendvereine. Schemaänderungen laufen über
`db/migrations/` (siehe [docs/db.md](docs/db.md)). Weil die Datenbank Recherchen enthält, die es nur dort
gibt, regelmäßig `etl/backup.py` ausführen.

Optional: `FDM_CONTACT="name@example.org"` setzt eine Kontaktangabe im User-Agent, wie es die
Wikimedia-Richtlinie empfiehlt. Das verringert die Drosselung durch Wikipedia.

## Datenmodell (Kurzüberblick, Details in [db/schema.sql](db/schema.sql))
- **Spiele:** `match` (Saison, Wettbewerb, Heim-/Gastverein) → `appearance` (Spieler je Spiel mit
  Verein, Startelf/Bank und Position) → `substitution` und `match_event` (Tore, Karten, Assist).
  Alle Ereignisse verweisen auf eine `appearance`. Dadurch sind Spieler und Verein eindeutig
  zugeordnet, ohne dass Angaben doppelt gespeichert werden.
- **Spieler:** `player`, `player_nationality`, `migration_background` (relativ zum Land des
  Vereins, Definition von Destatis; „kein Migrationshintergrund“ ist eine eigene geprüfte Zeile mit
  `basis='none'` und Herkunftsland = Vereinsland), `market_value`, `youth_career`, `squad_membership`.
  Landesteile des Vereinigten Königreichs gelten untereinander als Inland (britische Staatsangehörigkeit),
  ebenso Frankreich und seine Überseedepartements,
  siehe Regel in [docs/data-review.md](docs/data-review.md).
- **Herkunft in drei Angaben** (Sicht `v_player_origin`):
  - Geburtsland (`player.birth_country_id`)
  - Herkunft der Eltern (`migration_background` mit `basis='parent'`)
  - Verbandsnationalität, also die Nationalität, für die der Spieler spielt
    (`player_nationality.is_sporting`; laut Transfermarkt die erste Staatsangehörigkeit)

  Im Ausland geborene Spieler haben eine Zeile mit `basis='self'` und zusätzlich eine mit `basis='parent'`,
  wenn die Familie aus einem anderen Land stammt, zum Beispiel Davies: geboren in Ghana, Eltern aus Liberia.
- **Abgeleitete Werte werden nicht gespeichert (3NF):** Ergebnis → View `v_match_result`. Elfmeterschießen
  und Wertungen am grünen Tisch lassen sich nicht aus Toren ableiten und stehen deshalb in `match`;
  Spielliste je Verein → `v_club_season_matches`; Ausbildungsland → `v_player_training_country`;
  Abschlusstabelle → `v_league_table`; Diversität je Kaderspieler, Verein und Saison → `v_squad_diversity`
  (Grundlage des Dashboards).

## Bekannte Lücken
- **Bundesliga vor 2012/13:** 2006/07–2011/12 nur aus OpenLigaDB. Das Ergebnis steht in `match_score`;
  Torschützen gibt es erst ab 2009/10, nur mit Nachnamen. `openligadb_player` ordnet sie über Saison und
  Nachname (bei Namensgleichheit Verein) Transfermarkt-Spielern zu: 394 Treffer, 128 ohne Treffer als eigene
  Spieler ohne `tm_player_id`. Aufstellungen, Wechsel und Karten fehlen; 2012/13 hat ebenfalls keine Aufstellungen.
- **Recherche nur für den aktuellen Kader** (`v_current_squad`): Jugendvereine und Migrationshintergrund
  werden nur für die jüngste geladene Saison je Land recherchiert. Ausnahme: Serie A, LaLiga, Premier League und Ligue 1, dort für alle
  Spieler seit 2012/13 (`--all-seasons --country Italy|Spain|England|France`).
- **EFL Cup und Coupe de France fehlen im Quelldatensatz** (transfermarkt-datasets führt sie nicht).
- **Klub-WM 2025 fehlt im Quelldatensatz** (5 Bayern-Spiele). Für 2024/25 sind damit 51 von 56
  Pflichtspielen enthalten.
- Die Quelle liefert nur **eine Staatsangehörigkeit** je Spieler. Zweitstaatsangehörigkeiten kommen
  nur über die manuelle Prüfung des Migrationshintergrunds dazu.
- Nachspielzeit ist nicht getrennt verfügbar (`stoppage_minute` bleibt leer). Ein Wechsel ohne
  Einwechselspieler in den Quelldaten wird übersprungen.
- Ländernamen: Die Transfermarkt-Namen sind Standard, Varianten werden über `COUNTRY_ALIASES` in
  [etl/common.py](etl/common.py) abgebildet. Bei britischen Vereinen ermittelt das Skript über Wikidata
  den Landesteil (England, Scotland, Wales, Northern Ireland); diese, britische Überseegebiete und Kronbesitzungen gelten untereinander als Inland. Historische Staaten wie UdSSR, ČSSR,
  DDR und Jugoslawien bleiben als Geburtsland zum Zeitpunkt der Geburt erhalten. Das heutige Land des
  Geburtsorts steht in `player.birth_country_today_id`, die Sicht `v_player_origin` zeigt es als `birth_country_today`.
- Jugendvereine ohne Wikipedia-Link (kleine Amateurvereine) haben kein Land.
- Für Vereine außerhalb der erfassten Ligen (z.B. frühere Vereine aus dem Marktwertverlauf) ist
  das Land oft unbekannt.
