# `data/review/` – Manuell kuratierte Daten

Zurück zur [Übersicht](README.md) · [data/](data.md)

## Inhalt
| Datei | Inhalt | Import |
|---|---|---|
| `migration.csv` | Migrationshintergrund je Spieler und Bezugsland (Destatis-Definition) | `etl/import_review.py`, automatisch bei `load.py` |
| `player_birth.csv` | Geburtsort/-land und weitere Staatsangehörigkeiten, wo die Quelle sie nicht liefert | `etl/import_review.py`, automatisch bei `load.py` |
| `wikidata_birth.csv` | Recherchehilfe aus `etl/enrich_wikidata.py`: Geburtsort, Staatsbürgerschaften und Eltern-Staatsbürgerschaften laut Wikidata neben den DB-Werten. Wird bei jedem Lauf überschrieben, nicht von Hand pflegen | wird nicht importiert |
| `openligadb_player.csv` | Protokoll der Handkorrekturen an OpenLigaDB-Torschützen (Schreibfehler, Zusammenführungen, `match_method='manuell'`). Die Zuordnung selbst steht in der DB-Tabelle `openligadb_player` | wird nicht importiert |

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

### `player_birth.csv`
| Spalte | Bedeutung |
|---|---|
| `tm_player_id`, `player_name` | Spieler |
| `birth_place`, `birth_country` | überschreiben die Werte aus transfermarkt-datasets; leer = unverändert |
| `birth_country_today` | heutiges Land des Geburtsorts, nur bei historischem Geburtsstaat (UdSSR, ČSSR, Jugoslawien, DDR, Serbien und Montenegro) |
| `extra_citizenship` | weitere Staatsangehörigkeiten, getrennt mit `;` (nicht die Verbandsnationalität) |
| `source_url` | Beleg, falls vorhanden; leer bei manueller Angabe (dann in `description` vermerkt) |
| `description` | Herkunft der Angabe |
| `verified` | `1` = übernehmen |

## Contracts
- **Diese Dateien sind die Quelle, die Datenbank ist die Kopie.** Korrekturen immer hier.
- **Format:** UTF-8-CSV mit Kopfzeile. Ländernamen kanonisch wie in `etl/common.py`
  (z.B. `Cote d'Ivoire`, `Bosnia-Herzegovina`).
- **Eine Zeile je Spieler, Bezugsland und Herkunftsland.** Mehrere Zeilen pro Spieler sind erlaubt, zum Beispiel
  `self` mit Geburtsland und `parent` mit der Herkunft der Eltern.
- **Ausnahme `player_birth.csv`:** Geburtsort und -land sind nicht sensibel. Eine manuelle Angabe ohne URL ist
  erlaubt, wenn `description` sie als „Manuelle Angabe“ kennzeichnet.
- **`verified=1` nur mit Beleg** (für `migration.csv`): `source_url` muss die Aussage in `description` stützen.
  Unbelegtes wie Wissen aus dem Gedächtnis oder ein Hinweis aus einem Review bleibt `verified=0` und wird in
  `description` als „PRÜFEN“ markiert.
- **Maßstab für `verified=1`** (festgelegt nach der Research-Prüfung von Stufe 2):
  - `self`: Die Quelle nennt ein Geburtsland außerhalb des Bezugslands, und der Spieler hatte bei Geburt nicht die
    Staatsangehörigkeit des Bezugslands. Wer im Ausland geboren ist, aber über einen Elternteil von Geburt an
    Deutscher war, ist `parent`, nicht `self` (z.B. Jung, Wanner, Ramming).
  - `parent`: Die Quelle nennt **ausdrücklich einen Elternteil** und dessen Herkunft. Nur „of X descent“ oder eine
    Kategorie reicht nicht, denn die Herkunft kann auch von den Großeltern stammen. Solche Zeilen bekommen
    `verified=0` und den Vermerk „PRÜFEN: nur Abstammung/Kategorie belegt“.
  - `none`: Die Quelle sagt etwas über die Eltern. Eine Biografie ohne Hinweis reicht nicht und bekommt
    `verified=0` mit dem Vermerk „PRÜFEN: Biografie ohne Angaben zu den Eltern“.
  - Herkunftsland ist das heutige Land, nicht die Volkszugehörigkeit (z.B. Bosnien-Herzegowina für bosnische Kroaten).
    Historische Geburtsstaaten (Jugoslawien, ČSSR) werden auf das heutige Land abgebildet; der damalige Staat
    kommt in `description`.
  - `description` enthält nur, was die Quelle sagt, und ist nicht genauer als diese.
- **Regel Vereinigtes Königreich** (festgelegt bei Stufe 3, Premier League): England, Scotland, Wales und
  Northern Ireland gelten untereinander als Inland, weil Destatis auf die Staatsangehörigkeit abstellt und diese
  überall britisch ist. Ein in Schottland geborener Spieler eines englischen Vereins hat also `basis=none`
  (Herkunftsland = Bezugsland); dasselbe gilt für Eltern aus einem anderen Landesteil. Irland ist ein eigener
  Staat und bleibt Ausland. Britische Überseegebiete und Kronbesitzungen (z.B. Gibraltar, Montserrat, Bermuda,
  Guernsey, Jersey, Isle of Man) gelten ebenfalls als Inland (Liste `UK_NATIONS` in `etl/common.py`). Dasselbe gilt für Frankreich und seine Überseedepartements (Guadeloupe, Martinique, Französisch-Guayana,
  Réunion, Mayotte). Umgesetzt in `etl/common.py` (`UK_NATIONS`, `FRANCE_PARTS`, `same_state`).
- **Keine Ableitung aus Name oder Aussehen.**
- **Vorschlagsskripte hängen nur an** und überschreiben nie bestehende Zeilen.
- **Research-Läufe** (z.B. mit Claude Fable) ändern Zeilen hier und begründen jede Änderung in `description`.

## Erweitern
Neue Review-Datei: `<thema>.csv`, hier mit Spaltentabelle dokumentieren, Import nach dem Muster von
`etl/import_review.py` (nur `verified=1`) und in `load.py` einbinden.
