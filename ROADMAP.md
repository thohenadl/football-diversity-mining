# Roadmap

## Stufe 1 – MVP: FC Bayern München 2024/25 ✅
`python3 etl/load.py --club 27 --season 2024`
- [x] Pflichtspiele (Bundesliga, DFB-Pokal, Champions League), Aufstellungen, Positionen, Wechsel, Tore, Karten, Assists
- [x] Marktwertverlauf (gesamte Karriere), Jugendvereine mit Ausbildungsland
- [x] Migrationshintergrund: Review eingearbeitet (Herkunft der Eltern, Geburtsland, Verbandsnationalität)
- [ ] Research-Prüfung mit Claude Fable (siehe unten)
- [ ] Klub-WM 2025 nachtragen (fehlt in transfermarkt-datasets; Quelle z.B. Wikipedia oder FBref)

## Stufe 2 – alle Bundesliga-Vereine (in Arbeit)
`python3 etl/load.py --league L1 --season 2024`
- [x] 18 Vereine, 434 Pflichtspiele (306 Bundesliga, 45 DFB-Pokal, 1 Supercup, 82 europäisch), alle Checks grün
- [x] Elfmeterschießen und Wertung am grünen Tisch (Union gegen Bochum) als eigene Spalten in `match`
- [x] Jugendvereine: 543 von 599 Kaderspielern (1.426 Stationen); 56 ohne passenden Wikipedia-Artikel
- [x] Research-Prüfung mit Claude Opus (6 parallele Agenten): 707 Zeilen für 599 Spieler, 420 belegt importiert.
  353 Spieler haben mindestens eine geprüfte Zeile.
- [ ] 287 ungeprüfte Zeilen: 196 `none` ohne Angaben zu den Eltern, 88 `parent` nur mit Abstammung belegt,
  3 `self`. Sie brauchen bessere Quellen, z.B. Interviews, Vereins- oder Verbandsseiten oder die deutschsprachige Presse.
- Lädt alle 18 Vereine samt Pflichtspielen. Der Code bleibt unverändert, die Vereine der Liga
  stehen in `league_membership`.
- Aufwand liegt vor allem in der Migrationsprüfung (~500 Kaderspieler) und in der Laufzeit von
  `enrich_youth.py` wegen der Wikipedia-Drosselung.

## Stufe 2b – Bundesliga der letzten 20 Jahre
- [x] 2012/13–2025/26 aus transfermarkt-datasets (alle Pflichtspiele der Bundesliga-Vereine); 2012/13 ohne Aufstellungen
- [x] 2006/07–2011/12 aus OpenLigaDB: 1.836 Spiele mit Ergebnis (`match_score`), Torschützen ab 2009/10
- [x] Zuordnung OpenLigaDB → Transfermarkt: 394 von 522 Torschützen über Saison + Nachname
- [x] Schreibfehler korrigiert: 29 OpenLigaDB-IDs von Hand Transfermarkt-Spielern zugeordnet, Dubletten zusammengeführt
- [x] Fehlende Torschützen über Wikidata-Kader der Vereine und Namenssuche recherchiert (Transfermarkt-ID aus P2446)
- [x] Letzte 13 Torschützen je Spiel recherchiert (Spielberichte): alle 522 OpenLigaDB-Torschützen zugeordnet.
  Dabei OpenLigaDB-Fehler korrigiert, z.B. „Benagliu“ = Bunjaku, Epalle-Tor Hannover → Bochum, „Janjic“ = Jiráček
- [ ] Aufstellungen, Wechsel und Karten vor 2012/13 (keine freie Quelle bekannt)
- Recherche (Jugendvereine, Migration) nur für den aktuellen Kader (`v_current_squad`)

## Stufe 3 – Top-5-Ligen Europas (in Arbeit)
- [x] Serie A geladen: `python3 etl/load.py --league L1 --league IT1 --season 2024`.
  20 Vereine mit 380 Ligaspielen plus Coppa Italia, Supercoppa und europäischen Spielen; alle Checks grün.
- [x] Sonderfall Fiorentina – Inter (fortgesetzt ab Minute 16, Wiedereinwechslungen) im Check berücksichtigt
- [x] Historische Geburtsstaaten der Serie-A-Kader zugeordnet (18 Spieler)
- [x] Jugendvereine Serie A: 3.134 von 3.769 Ligaspielern
- [x] Datenbank dauerhaft und inkrementell: kein Neuaufbau, keine erneute Recherche, Migrationen und Backups
- [x] Research-Prüfung Serie A: 7 Opus-Batches + Wikidata-Sammelabfrage, 537 belegte Zeilen für 454 Spieler
- [ ] 449 ungeprüfte Serie-A-Zeilen (Eltern unbelegt, Italiener seit Geburt unklar)
- [x] Premier League 2024/25 geladen (499 Spiele), 725 Migrationsvorschläge (Bezugsland England)
- [x] Regel: Landesteile des Vereinigten Königreichs gelten untereinander als Inland
- [x] Wikidata-Methode Premier League: 350 von 368 `self`-Zeilen belegt (Geburtsort im Ausland, keine britische Staatsbürgerschaft)
- [ ] Premier League offen: 18 `self` (britisch seit Geburt?/widersprüchlich), 313 `none`, 44 `parent` (Eltern unbelegt)
- [ ] EFL Cup und Coupe de France fehlen im Quelldatensatz (transfermarkt-datasets führt sie nicht)
- [x] LaLiga 2024/25 geladen (503 Spiele, Barcelona 88 Punkte), 761 Migrationsvorschläge (Bezugsland Spain)
- [x] Wikidata-Methode LaLiga: 224 von 249 `self`-Zeilen belegt
- [ ] LaLiga offen: 25 `self`, 477 `none`, 35 `parent`
- [x] Ligue 1 2024/25 geladen (344 Spiele, PSG 84 Punkte), 659 Migrationsvorschläge (Bezugsland France)
- [x] Regel: französische Überseedepartements gelten als Inland Frankreichs
- [x] Wikidata-Methode Ligue 1: 248 von 299 `self`-Zeilen belegt
- [ ] Ligue 1 offen: 51 `self`, 257 `none`, 103 `parent`
- [x] Opus-Recherche Wikipedia (12 Batches): 186 weitere Zeilen belegt (England 424, Spain 265, France 316 belegt)
- [ ] Nachlauf mit wenigen parallelen Agenten: Ligue-1-Batches 5/6 (Wikipedia-Drosselung)
- [x] Zweiter Lauf mit Websuche: Spain_1, ES01, England_1, France_1–3 (England 427, France 393, Spain 270 belegt)
- [x] Vollständige Recherche England/Spanien nach 5 Batches (EN01–02, ES02–04: 1 Beleg) beendet (Entscheidung 14.12.2026): `none`-Vorschläge im Inland Geborener bleiben ungeprüft, weil Quellen die Herkunft beider Eltern fast nie nennen. Sie werden nicht importiert.
- [x] Serie A 2012/13–2025/26 geladen (5.320 Spiele); Migrationsvorschläge und Wikidata-Methode für alle 3.929 Spieler italienischer Vereine (`--all-seasons --country Italy`): 1.939 Zeilen belegt
- [x] LaLiga 2012/13–2025/26 geladen (5.320 Spiele); Migrationsvorschläge und Wikidata-Methode für alle 3.440 Spieler spanischer Vereine: 1.259 Zeilen belegt
- [x] Premier League 2012/13–2025/26 geladen (5.320 Spiele); Migrationsvorschläge und Wikidata-Methode für alle 3.396 Spieler englischer Vereine: 1.718 Zeilen belegt
- [x] Nachweise Premier League: offene `self`-/`parent`-Vorschläge (360 Spieler, PL01–PL09) recherchiert, Belege nur mit im Lauf abgerufener Quelle
- [x] Ligue 1 2012/13–2025/26 geladen (4.997 Spiele, 2019/20 abgebrochen); Migrationsvorschläge und Wikidata-Methode für alle 3.481 Spieler französischer Vereine: 1.321 Zeilen belegt
- [x] Jugendvereine für alle Ligaspieler der Top-5-Ligen (14.12.2026, Zuordnung über Transfermarkt-ID → Wikidata → enwiki): Serie A 3.134/3.769, LaLiga 2.988/3.295, Premier League 2.976/3.146, Ligue 1 2.794/3.434, Bundesliga 2.454/2.782. Rest ohne enwiki-Artikel oder ohne Jugendvereine in der Infobox (`data/cache/youth_miss.json`); offen: andere Sprachversionen (it/es/fr/de) als zweite Quelle
`python3 etl/load.py --league L1 --league GB1 --league ES1 --league IT1 --league FR1 --season 2024`
- Der Migrationshintergrund wird je Spieler relativ zum Land seines Vereins bestimmt. Das Schema
  unterstützt dafür mehrere Bezugsländer.
- Prüfen: SQLite reicht für das Volumen. Ein Wechsel zu PostgreSQL lohnt sich erst, wenn mehrere
  Nutzer oder Dienste gleichzeitig schreiben.

## Abschluss jeder Stufe – Research-Prüfung der Spielerliste
- Die Spielerliste mit Migrationshintergrund, Herkunft der Eltern und Verbandsnationalität
  (`data/review/migration.csv` bzw. die Sicht `v_player_origin`) einmal von Claude Fable gegen Quellen
  prüfen lassen.
- Abweichungen in die CSV übernehmen, belegte Zeilen auf `verified=1` setzen.

## Spätes Arbeitspaket – UI zur Auswertung der Diversitätsdaten
- Dashboard: Anteil an Spielern mit Migrationshintergrund und Ausbildungsländern je Verein, Liga
  und Saison; Einsatzminuten und Marktwert nach Herkunft; Entwicklung über Saisons
- Voraussetzung: Stufe 2 abgeschlossen und Migrationsdaten geprüft
- Technik offen (z.B. Datasette, Streamlit oder eine Web-App auf der SQLite-Datei)

## Optional
- Mehrere Saisons je Lauf (`--season` mehrfach), damit Zeitreihen möglich werden
- Zweitstaatsangehörigkeiten und Nationalmannschaftszugehörigkeit (`player_nationality.is_sporting`) aus Wikidata
