-- Views für das Dashboard: Abschlusstabelle und Faktentabelle Diversität
DROP VIEW IF EXISTS v_squad_diversity;
DROP VIEW IF EXISTS v_league_table;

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
