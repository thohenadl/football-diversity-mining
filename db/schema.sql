-- Football Diversity Mining – normalisiertes Schema (3NF), SQLite-Dialekt
PRAGMA foreign_keys = ON;

-- ---------- Verwaltung ----------
-- Angewendete Migrationen aus db/migrations/ (Dateiname). Eine neue DB aus diesem Schema gilt als
-- auf dem Stand aller vorhandenen Migrationen.
CREATE TABLE schema_migration (
  version     TEXT PRIMARY KEY,                -- z.B. '002_add_column.sql'
  applied_at  TEXT NOT NULL
);

-- ---------- Stammdaten ----------
CREATE TABLE country (
  country_id   INTEGER PRIMARY KEY,
  iso3         TEXT UNIQUE,                   -- z.B. DEU, TUR (Quelle liefert nur Namen)
  name         TEXT NOT NULL UNIQUE           -- englischer Name laut Quelle, z.B. 'Germany'
);

CREATE TABLE source (                          -- Herkunft jeder recherchierten Angabe
  source_id    INTEGER PRIMARY KEY,
  url          TEXT NOT NULL UNIQUE,
  publisher    TEXT,                           -- z.B. transfermarkt, fbref, kicker, wikipedia
  retrieved_at TEXT NOT NULL                   -- ISO-8601
);

CREATE TABLE club (
  club_id      INTEGER PRIMARY KEY,
  name         TEXT NOT NULL,
  country_id   INTEGER REFERENCES country,     -- NULL = unbekannt (z.B. ausländische Pokalgegner)
  tm_club_id   INTEGER UNIQUE                  -- externe Transfermarkt-ID
);

CREATE TABLE season (
  season_id    INTEGER PRIMARY KEY,
  label        TEXT NOT NULL UNIQUE,           -- '2023/24'
  start_date   TEXT NOT NULL,
  end_date     TEXT NOT NULL,
  CHECK (start_date < end_date)
);

CREATE TABLE competition_type (
  competition_type_id INTEGER PRIMARY KEY,
  name         TEXT NOT NULL UNIQUE            -- Liga, Pokal, International, Supercup, Testspiel
);

CREATE TABLE competition (
  competition_id      INTEGER PRIMARY KEY,
  name                TEXT NOT NULL UNIQUE,    -- Bundesliga, DFB-Pokal, UEFA Champions League
  competition_type_id INTEGER NOT NULL REFERENCES competition_type,
  country_id          INTEGER REFERENCES country,  -- NULL bei internationalen Wettbewerben
  tm_code             TEXT UNIQUE                  -- Transfermarkt-Code, z.B. 'L1', 'CL'
);

CREATE TABLE position (
  position_id  INTEGER PRIMARY KEY,
  code         TEXT NOT NULL UNIQUE,           -- Transfermarkt-Bezeichnung, z.B. 'Centre-Back'
  name         TEXT NOT NULL,
  line         TEXT NOT NULL CHECK (line IN ('GK','DEF','MID','ATT'))
);

-- Welche Vereine spielen in welcher Saison in welcher Liga (Basis für Ausbaustufen)
CREATE TABLE league_membership (
  club_id        INTEGER NOT NULL REFERENCES club,
  season_id      INTEGER NOT NULL REFERENCES season,
  competition_id INTEGER NOT NULL REFERENCES competition,
  PRIMARY KEY (club_id, season_id, competition_id)
);

-- ---------- Spieler ----------
CREATE TABLE player (
  player_id        INTEGER PRIMARY KEY,
  full_name        TEXT NOT NULL,
  known_as         TEXT,
  birth_date       TEXT,
  birth_place      TEXT,
  birth_country_id INTEGER REFERENCES country,  -- Staat zum Zeitpunkt der Geburt (auch historisch, z.B. CSSR)
  birth_country_today_id INTEGER REFERENCES country, -- heutiges Land des Geburtsorts; nur gesetzt, wenn
                                                     -- birth_country_id ein historischer Staat ist
  tm_player_id     INTEGER UNIQUE
);

CREATE TABLE player_nationality (              -- mehrere Staatsbürgerschaften möglich
  player_id    INTEGER NOT NULL REFERENCES player,
  country_id   INTEGER NOT NULL REFERENCES country,
  is_sporting  INTEGER NOT NULL DEFAULT 0 CHECK (is_sporting IN (0,1)), -- Verbandsnationalität
  PRIMARY KEY (player_id, country_id)
);

-- Migrationshintergrund relativ zum Bezugsland (= Land des Vereins).
-- Ein Spieler kann je Bezugsland mehrere Herkunftsländer haben (z.B. Vater/Mutter).
-- Auch 'kein Migrationshintergrund' wird als geprüfte Zeile gespeichert (basis = 'none').
CREATE TABLE migration_background (
  player_id            INTEGER NOT NULL REFERENCES player,
  reference_country_id INTEGER NOT NULL REFERENCES country,
  origin_country_id    INTEGER NOT NULL REFERENCES country,
  -- Destatis: Person selbst oder mind. ein Elternteil nicht mit Staatsangehörigkeit
  -- des Bezugslandes geboren.
  -- self = selbst zugewandert, parent = über Elternteil, none = geprüft: kein Migrationshintergrund
  -- (dann origin_country_id = reference_country_id)
  basis                TEXT NOT NULL CHECK (basis IN ('self','parent','none')),
  description          TEXT NOT NULL,          -- Kurzbeschreibung, nur öffentlich belegte Angaben
  source_id            INTEGER NOT NULL REFERENCES source,
  verified             INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0,1)), -- manuell geprüft
  PRIMARY KEY (player_id, reference_country_id, origin_country_id),
  CHECK ((basis = 'none') = (reference_country_id = origin_country_id))
);

CREATE TABLE squad_membership (                -- Kaderzugehörigkeit je Saison
  player_id    INTEGER NOT NULL REFERENCES player,
  club_id      INTEGER NOT NULL REFERENCES club,
  season_id    INTEGER NOT NULL REFERENCES season,
  shirt_number INTEGER,
  joined_on    TEXT,
  left_on      TEXT,
  PRIMARY KEY (player_id, club_id, season_id)
);

CREATE TABLE market_value (                    -- Marktwertverlauf (Transfermarkt)
  player_id    INTEGER NOT NULL REFERENCES player,
  valued_on    TEXT NOT NULL,                  -- Saison ist über das Datum ableitbar (kein season_id -> 3NF)
  value_eur    INTEGER NOT NULL CHECK (value_eur >= 0),
  club_id      INTEGER REFERENCES club,        -- Verein zum Bewertungszeitpunkt laut Quelle
  source_id    INTEGER NOT NULL REFERENCES source,
  PRIMARY KEY (player_id, valued_on)
);

-- Nice-to-have: Jugendvereine; Ausbildungsland = club.country_id (abgeleitet, nicht gespeichert)
CREATE TABLE youth_career (
  player_id    INTEGER NOT NULL REFERENCES player,
  club_id      INTEGER NOT NULL REFERENCES club,
  from_year    INTEGER,
  to_year      INTEGER,
  source_id    INTEGER REFERENCES source,
  PRIMARY KEY (player_id, club_id, from_year)
);

-- ---------- Spiele ----------
CREATE TABLE match (
  match_id       INTEGER PRIMARY KEY,
  season_id      INTEGER NOT NULL REFERENCES season,
  competition_id INTEGER NOT NULL REFERENCES competition,
  round          TEXT,                         -- '12. Spieltag', 'Achtelfinale'
  kickoff        TEXT NOT NULL,
  home_club_id   INTEGER NOT NULL REFERENCES club,
  away_club_id   INTEGER NOT NULL REFERENCES club,
  venue          TEXT,
  -- Nicht aus Ereignissen ableitbar, daher gespeichert:
  penalties_home INTEGER,                      -- Elfmeterschießen (NULL = keins)
  penalties_away INTEGER,
  awarded_home   INTEGER,                      -- Wertung am grünen Tisch (NULL = keine)
  awarded_away   INTEGER,
  tm_game_id     INTEGER UNIQUE,
  source_id      INTEGER REFERENCES source,
  CHECK (home_club_id <> away_club_id),
  CHECK ((penalties_home IS NULL) = (penalties_away IS NULL)),
  CHECK ((awarded_home IS NULL) = (awarded_away IS NULL)),
  UNIQUE (competition_id, kickoff, home_club_id)
  -- Ergebnis wird NICHT gespeichert: aus match_event ableitbar (siehe View v_match_result);
  -- nur bei fehlenden/unvollständigen Ereignissen in der Quelle steht es in match_score
);

-- Ein Eintrag je eingesetztem/nominiertem Spieler und Spiel: Startelf, Bank, Position
CREATE TABLE appearance (
  appearance_id INTEGER PRIMARY KEY,
  match_id      INTEGER NOT NULL REFERENCES match,
  player_id     INTEGER NOT NULL REFERENCES player,
  club_id       INTEGER NOT NULL REFERENCES club,
  is_starter    INTEGER NOT NULL CHECK (is_starter IN (0,1)),
  position_id   INTEGER REFERENCES position,   -- Position in DIESEM Spiel
  shirt_number  INTEGER,
  UNIQUE (match_id, player_id)
);

CREATE TABLE substitution (
  substitution_id   INTEGER PRIMARY KEY,
  match_id          INTEGER NOT NULL REFERENCES match,
  minute            INTEGER NOT NULL,
  stoppage_minute   INTEGER,                   -- 45+2 -> minute 45, stoppage 2
  player_off_app_id INTEGER NOT NULL REFERENCES appearance,
  player_on_app_id  INTEGER NOT NULL UNIQUE REFERENCES appearance,
  CHECK (player_off_app_id <> player_on_app_id)
);

CREATE TABLE event_type (
  event_type_id INTEGER PRIMARY KEY,
  code          TEXT NOT NULL UNIQUE,          -- GOAL, PENALTY_GOAL, OWN_GOAL, YELLOW, SECOND_YELLOW, RED
  is_goal       INTEGER NOT NULL CHECK (is_goal IN (0,1))
);

CREATE TABLE match_event (
  event_id          INTEGER PRIMARY KEY,
  match_id          INTEGER NOT NULL REFERENCES match,
  event_type_id     INTEGER NOT NULL REFERENCES event_type,
  minute            INTEGER NOT NULL,
  stoppage_minute   INTEGER,
  appearance_id     INTEGER NOT NULL REFERENCES appearance,  -- Spieler + Verein über appearance
  assist_app_id     INTEGER REFERENCES appearance          -- Nice-to-have: Assist
);

-- Offizielles Ergebnis für Spiele, deren Ereignisse in der Quelle fehlen oder unvollständig sind
-- (OpenLigaDB 2006/07-2008/09 ohne Torschützen). Hat ein Spiel einen Eintrag, gilt dieser.
CREATE TABLE match_score (
  match_id   INTEGER PRIMARY KEY REFERENCES match,
  home_goals INTEGER NOT NULL CHECK (home_goals >= 0),
  away_goals INTEGER NOT NULL CHECK (away_goals >= 0)
);

-- Zuordnung OpenLigaDB -> interne IDs (Transfermarkt-ID über club.tm_club_id / player.tm_player_id)
CREATE TABLE openligadb_club (
  ol_team_id INTEGER PRIMARY KEY,
  club_id    INTEGER NOT NULL REFERENCES club
);

CREATE TABLE openligadb_match (
  ol_match_id INTEGER PRIMARY KEY,
  match_id    INTEGER NOT NULL UNIQUE REFERENCES match
);

-- Torschützen haben bei OpenLigaDB nur Nachname und eigene ID. match_method:
--   verein_nachname = eindeutiger Treffer über Verein + Saison + Nachname im Transfermarkt-Datensatz
--   manuell         = von Hand zugeordnet
--   ohne_treffer    = kein eindeutiger Treffer; eigener Spieler ohne tm_player_id
CREATE TABLE openligadb_player (
  ol_player_id INTEGER PRIMARY KEY,
  ol_name      TEXT NOT NULL,
  player_id    INTEGER NOT NULL REFERENCES player,
  match_method TEXT NOT NULL CHECK (match_method IN ('verein_nachname', 'manuell', 'ohne_treffer'))
);

-- ---------- Abgeleitete Sichten ----------
-- Spielergebnis aus Toren; Elfmeterschießen und Wertung am grünen Tisch separat,
-- final_* = gewertetes Endergebnis ohne Elfmeterschießen
CREATE VIEW v_match_result AS
SELECT g.match_id,
       COALESCE(ms.home_goals, g.home_goals) AS home_goals,
       COALESCE(ms.away_goals, g.away_goals) AS away_goals,
       m.penalties_home, m.penalties_away,
       COALESCE(m.awarded_home, ms.home_goals, g.home_goals) AS final_home,
       COALESCE(m.awarded_away, ms.away_goals, g.away_goals) AS final_away
FROM (
  SELECT m.match_id,
    SUM(CASE WHEN et.is_goal=1 AND ((et.code<>'OWN_GOAL' AND a.club_id=m.home_club_id)
                                 OR (et.code='OWN_GOAL' AND a.club_id=m.away_club_id)) THEN 1 ELSE 0 END) AS home_goals,
    SUM(CASE WHEN et.is_goal=1 AND ((et.code<>'OWN_GOAL' AND a.club_id=m.away_club_id)
                                 OR (et.code='OWN_GOAL' AND a.club_id=m.home_club_id)) THEN 1 ELSE 0 END) AS away_goals
  FROM match m
  LEFT JOIN match_event me ON me.match_id = m.match_id
  LEFT JOIN event_type et  ON et.event_type_id = me.event_type_id
  LEFT JOIN appearance a   ON a.appearance_id = me.appearance_id
  GROUP BY m.match_id
) g JOIN match m ON m.match_id = g.match_id
LEFT JOIN match_score ms ON ms.match_id = g.match_id;

-- Alle Spiele eines Vereins je Saison, sortiert nach Wettbewerb
CREATE VIEW v_club_season_matches AS
SELECT c.club_id, c.name AS club, s.label AS season, comp.name AS competition,
       m.match_id, m.round, m.kickoff, hc.name AS home, ac.name AS away,
       r.home_goals, r.away_goals, r.penalties_home, r.penalties_away, r.final_home, r.final_away
FROM match m
JOIN club c        ON c.club_id IN (m.home_club_id, m.away_club_id)
JOIN season s      ON s.season_id = m.season_id
JOIN competition comp ON comp.competition_id = m.competition_id
JOIN club hc ON hc.club_id = m.home_club_id
JOIN club ac ON ac.club_id = m.away_club_id
JOIN v_match_result r ON r.match_id = m.match_id
ORDER BY comp.name, m.kickoff;

-- Ausbildungsland(-länder) je Spieler, abgeleitet aus Jugendvereinen
CREATE VIEW v_player_training_country AS
SELECT DISTINCT yc.player_id, cl.country_id
FROM youth_career yc JOIN club cl ON cl.club_id = yc.club_id;

-- Herkunft je Spieler in drei Dimensionen: Geburtsland, Herkunft der Eltern, Verbandsnationalität
CREATE VIEW v_player_origin AS
SELECT p.player_id, p.full_name,
       bc.name AS birth_country,
       COALESCE(bt.name, bc.name) AS birth_country_today,
       (SELECT GROUP_CONCAT(oc.name, '; ') FROM migration_background mb
          JOIN country oc ON oc.country_id = mb.origin_country_id
         WHERE mb.player_id = p.player_id AND mb.basis = 'parent') AS parents_origin,
       (SELECT sc.name FROM player_nationality pn JOIN country sc ON sc.country_id = pn.country_id
         WHERE pn.player_id = p.player_id AND pn.is_sporting = 1) AS sporting_nationality,
       (SELECT GROUP_CONCAT(DISTINCT mb.basis) FROM migration_background mb
         WHERE mb.player_id = p.player_id) AS migration_basis
FROM player p
LEFT JOIN country bc ON bc.country_id = p.birth_country_id
LEFT JOIN country bt ON bt.country_id = p.birth_country_today_id;

-- Abschlusstabelle je Liga und Saison aus den gewerteten Ergebnissen (3/1/0 Punkte).
-- Rang nach Punkten, Tordifferenz, Toren; ligaspezifische Regeln (z.B. direkter Vergleich in der
-- Serie A) sind nicht abgebildet, Gleichstände bekommen denselben Rang.
CREATE VIEW v_league_table AS
WITH games AS (
  SELECT m.season_id, m.competition_id, m.home_club_id AS club_id, r.final_home AS gf, r.final_away AS ga
  FROM match m JOIN v_match_result r ON r.match_id = m.match_id
  UNION ALL
  SELECT m.season_id, m.competition_id, m.away_club_id, r.final_away, r.final_home
  FROM match m JOIN v_match_result r ON r.match_id = m.match_id
), agg AS (
  SELECT g.season_id, g.competition_id, g.club_id, COUNT(*) AS played,
         SUM(CASE WHEN g.gf > g.ga THEN 1 ELSE 0 END) AS won,
         SUM(CASE WHEN g.gf = g.ga THEN 1 ELSE 0 END) AS drawn,
         SUM(CASE WHEN g.gf < g.ga THEN 1 ELSE 0 END) AS lost,
         SUM(g.gf) AS goals_for, SUM(g.ga) AS goals_against
  FROM games g
  JOIN competition c ON c.competition_id = g.competition_id
  JOIN competition_type ct ON ct.competition_type_id = c.competition_type_id
  WHERE ct.name = 'Liga'
  GROUP BY g.season_id, g.competition_id, g.club_id
)
SELECT a.season_id, s.label AS season, a.competition_id, comp.name AS league, a.club_id, cl.name AS club,
       a.played, a.won, a.drawn, a.lost, a.goals_for, a.goals_against,
       a.goals_for - a.goals_against AS goal_diff,
       3 * a.won + a.drawn AS points,
       RANK() OVER (PARTITION BY a.season_id, a.competition_id
                    ORDER BY 3 * a.won + a.drawn DESC, a.goals_for - a.goals_against DESC, a.goals_for DESC) AS league_rank
FROM agg a
JOIN season s         ON s.season_id = a.season_id
JOIN competition comp ON comp.competition_id = a.competition_id
JOIN club cl          ON cl.club_id = a.club_id;

-- Faktentabelle fürs Dashboard: eine Zeile je Kaderspieler, Verein und Saison mit Liga, Platzierung
-- und Diversitätsmerkmalen relativ zum Land des Vereins. NULL = unbekannt (nicht: "nein").
--   foreign_born          heutiges Geburtsland <> Vereinsland
--   foreign_national      Verbandsnationalität <> Vereinsland
--   migration_background  1/0 nur aus geprüften Einträgen (Destatis), sonst NULL
--   trained_in_country    mind. ein Jugendverein im Vereinsland; NULL ohne bekannte Jugendvereine
CREATE VIEW v_squad_diversity AS
SELECT sm.player_id, COALESCE(p.known_as, p.full_name) AS player, sm.club_id, cl.name AS club,
       s.label AS season, comp.name AS league, cc.name AS club_country, lt.league_rank, lt.points,
       (SELECT pos.line FROM appearance a JOIN match m ON m.match_id = a.match_id
          JOIN position pos ON pos.position_id = a.position_id
         WHERE a.player_id = sm.player_id AND a.club_id = sm.club_id AND m.season_id = sm.season_id
         GROUP BY pos.line ORDER BY COUNT(*) DESC, pos.line LIMIT 1) AS line,
       (SELECT COUNT(*) FROM appearance a JOIN match m ON m.match_id = a.match_id
         WHERE a.player_id = sm.player_id AND a.club_id = sm.club_id AND m.season_id = sm.season_id
           AND m.competition_id = lm.competition_id
           AND (a.is_starter = 1 OR a.appearance_id IN (SELECT player_on_app_id FROM substitution))) AS league_games,
       COALESCE(bt.name, bc.name) AS birth_country,
       sc.name AS sporting_nationality,
       (SELECT GROUP_CONCAT(oc.name, '; ') FROM migration_background mb
          JOIN country oc ON oc.country_id = mb.origin_country_id
         WHERE mb.player_id = sm.player_id AND mb.reference_country_id = cl.country_id
           AND mb.verified = 1 AND mb.basis <> 'none') AS origin_countries,
       (SELECT MIN(mb.basis) FROM migration_background mb
         WHERE mb.player_id = sm.player_id AND mb.reference_country_id = cl.country_id
           AND mb.verified = 1) AS migration_basis,
       CASE WHEN COALESCE(p.birth_country_today_id, p.birth_country_id) IS NULL THEN NULL
            WHEN COALESCE(p.birth_country_today_id, p.birth_country_id) <> cl.country_id THEN 1 ELSE 0 END AS foreign_born,
       CASE WHEN sc.country_id IS NULL THEN NULL
            WHEN sc.country_id <> cl.country_id THEN 1 ELSE 0 END AS foreign_national,
       CASE WHEN EXISTS (SELECT 1 FROM migration_background mb
                          WHERE mb.player_id = sm.player_id AND mb.reference_country_id = cl.country_id
                            AND mb.verified = 1 AND mb.basis <> 'none') THEN 1
            WHEN EXISTS (SELECT 1 FROM migration_background mb
                          WHERE mb.player_id = sm.player_id AND mb.reference_country_id = cl.country_id
                            AND mb.verified = 1) THEN 0 END AS migration_background,
       CASE WHEN NOT EXISTS (SELECT 1 FROM youth_career yc WHERE yc.player_id = sm.player_id) THEN NULL
            WHEN EXISTS (SELECT 1 FROM v_player_training_country t
                          WHERE t.player_id = sm.player_id AND t.country_id = cl.country_id) THEN 1 ELSE 0 END AS trained_in_country
FROM squad_membership sm
JOIN player p  ON p.player_id = sm.player_id
JOIN club cl   ON cl.club_id = sm.club_id
JOIN season s  ON s.season_id = sm.season_id
LEFT JOIN country cc ON cc.country_id = cl.country_id
LEFT JOIN country bc ON bc.country_id = p.birth_country_id
LEFT JOIN country bt ON bt.country_id = p.birth_country_today_id
LEFT JOIN player_nationality pn ON pn.player_id = sm.player_id AND pn.is_sporting = 1
LEFT JOIN country sc ON sc.country_id = pn.country_id
LEFT JOIN (league_membership lm
           JOIN competition comp ON comp.competition_id = lm.competition_id
           JOIN competition_type ct ON ct.competition_type_id = comp.competition_type_id AND ct.name = 'Liga')
       ON lm.club_id = sm.club_id AND lm.season_id = sm.season_id
LEFT JOIN v_league_table lt ON lt.club_id = sm.club_id AND lt.season_id = sm.season_id
                           AND lt.competition_id = lm.competition_id;
DROP VIEW IF EXISTS v_current_squad;
CREATE VIEW v_current_squad AS
SELECT sm.player_id, sm.club_id, sm.season_id
FROM squad_membership sm
JOIN club c ON c.club_id = sm.club_id
JOIN season s ON s.season_id = sm.season_id
WHERE s.start_date = (
  SELECT MAX(s2.start_date) FROM squad_membership sm2
  JOIN club c2 ON c2.club_id = sm2.club_id
  JOIN season s2 ON s2.season_id = sm2.season_id
  WHERE c2.country_id IS c.country_id);

-- ---------- Indizes ----------
-- Einsätze je Spieler und Verein (v_squad_diversity: Mannschaftsteil, Ligaeinsätze); ohne Index
-- durchsucht die Sicht für jede Kaderzeile alle Einsätze.
CREATE INDEX idx_appearance_player_club ON appearance (player_id, club_id);
