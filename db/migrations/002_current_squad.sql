-- Aktueller Kader: Kaderzugehörigkeit in der jüngsten geladenen Saison des jeweiligen Vereinslandes.
-- Recherche (Jugendvereine, Migration) läuft nur für diese Spieler; ältere Saisons bleiben ohne Recherche.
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
