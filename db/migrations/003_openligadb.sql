-- OpenLigaDB als zweite Quelle (Bundesliga vor 2012/13): offizielles Ergebnis und ID-Zuordnungen.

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

DROP VIEW IF EXISTS v_match_result;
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
