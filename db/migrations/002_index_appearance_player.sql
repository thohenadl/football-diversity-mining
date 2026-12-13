-- Index für v_squad_diversity: Einsätze je Spieler und Verein
CREATE INDEX IF NOT EXISTS idx_appearance_player_club ON appearance (player_id, club_id);
