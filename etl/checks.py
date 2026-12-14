"""Konsistenzprüfungen auf data/football.db. Exit-Code 1 bei Fehlern, Hinweise nur informativ."""
import sys

from common import COUNTRY_ALIASES, HISTORICAL_STATES, connect, read_csv

ERRORS = {
    "Ergebnis aus Ereignissen weicht vom offiziellen Ergebnis ab": None,  # Sonderfall unten
    "Team mit ungleich 11 Startern": """
        SELECT m.match_id, a.club_id, SUM(a.is_starter) FROM match m JOIN appearance a USING (match_id)
        WHERE m.tm_game_id IS NULL OR m.tm_game_id NOT IN (2767519, 3451032, 3451476)
        GROUP BY m.match_id, a.club_id HAVING SUM(a.is_starter) NOT IN (0, 11)""",
    # Ausnahmen: Startelf schon im Quelldatensatz unvollständig/überzählig (LaLiga: Eibar 12 am 29.11.2016,
    # Elche 9 am 13.12.2020, Granada 5 am 23.05.2021)
    # Ausnahme: Wiedereinwechslung, z.B. bei fortgesetzten Spielen (Fiorentina - Inter 2024/25, ab Minute 16)
    "Einwechselspieler steht in der Startelf (ohne vorherige Auswechslung)": """
        SELECT s.substitution_id FROM substitution s JOIN appearance a ON a.appearance_id = s.player_on_app_id
        WHERE a.is_starter = 1 AND NOT EXISTS (
            SELECT 1 FROM substitution s0 WHERE s0.match_id = s.match_id
              AND s0.player_off_app_id = s.player_on_app_id AND s0.minute <= s.minute)""",
    "Wechsel/Ereignis verweist auf Appearance eines anderen Spiels": """
        SELECT s.substitution_id FROM substitution s
        JOIN appearance a1 ON a1.appearance_id = s.player_off_app_id
        JOIN appearance a2 ON a2.appearance_id = s.player_on_app_id
        WHERE a1.match_id <> s.match_id OR a2.match_id <> s.match_id
        UNION ALL
        SELECT e.event_id FROM match_event e JOIN appearance a ON a.appearance_id = e.appearance_id
        WHERE a.match_id <> e.match_id""",
    "Verein spielt nicht in diesem Spiel": """
        SELECT a.appearance_id FROM appearance a JOIN match m USING (match_id)
        WHERE a.club_id NOT IN (m.home_club_id, m.away_club_id)""",
    "Nicht vereinheitlichter Ländername": "SELECT name FROM country WHERE name IN ({})".format(
        ", ".join("'" + a.replace("'", "''") + "'" for a in COUNTRY_ALIASES if a != COUNTRY_ALIASES[a])),
    # Ausnahme: Ligue 1 2019/20 nach 28 Spieltagen abgebrochen (Corona), PSG - Strasbourg nie nachgeholt
    "Ligatabelle: Verein mit abweichender Spielzahl": """
        SELECT club FROM v_league_table t WHERE NOT (t.season_id = (SELECT season_id FROM season WHERE label = '2019/20')
            AND t.competition_id = (SELECT competition_id FROM competition WHERE tm_code = 'FR1')) AND played <> (
            SELECT MAX(played) FROM v_league_table t2
            WHERE t2.season_id = t.season_id AND t2.competition_id = t.competition_id)""",
    "Migrationseintrag ungeprüft": "SELECT player_id FROM migration_background WHERE verified = 0",
}
HINTS = {
    "Spiel mit match_score, dessen Tore als Ereignisse unvollständig sind (z.B. OpenLigaDB vor 2009/10)": """
        SELECT ms.match_id FROM match_score ms JOIN match_event e USING (match_id)
        JOIN event_type et USING (event_type_id) WHERE et.is_goal = 1
        GROUP BY ms.match_id HAVING COUNT(*) <> MAX(ms.home_goals + ms.away_goals)
        UNION SELECT ms.match_id FROM match_score ms WHERE ms.home_goals + ms.away_goals > 0
          AND NOT EXISTS (SELECT 1 FROM match_event e WHERE e.match_id = ms.match_id)""",
    "Team ohne Aufstellung im Datensatz (z.B. Bundesliga 2012/13)": """
        SELECT m.match_id, a.club_id FROM match m JOIN appearance a USING (match_id)
        GROUP BY m.match_id, a.club_id HAVING SUM(a.is_starter) = 0""",
    "Vereine ohne Land": "SELECT name FROM club WHERE country_id IS NULL",
    "Appearances ohne Position (meist Bank ohne Einsatz)": "SELECT appearance_id FROM appearance WHERE position_id IS NULL",
    "Land 'United Kingdom' (Landesteil nicht ermittelbar)": "SELECT 1 FROM club c JOIN country co USING (country_id) WHERE co.name = 'United Kingdom'",
    "Aktuelle Kaderspieler mit historischem Geburtsstaat ohne heutiges Land": """
        SELECT DISTINCT p.player_id FROM v_current_squad sm JOIN player p USING (player_id)
        JOIN country c ON c.country_id = p.birth_country_id
        WHERE p.birth_country_today_id IS NULL AND c.name IN ({})""".format(
        ", ".join("'" + h + "'" for h in HISTORICAL_STATES)),
    "Aktuelle Kaderspieler ohne geprüften Migrationseintrag": """
        SELECT DISTINCT sm.player_id FROM v_current_squad sm
        WHERE sm.player_id NOT IN (SELECT player_id FROM migration_background)""",
    "Ligatabelle: Gleichstand im Rang (Punkte, Tordifferenz, Tore)": """
        SELECT season_id, competition_id, league_rank FROM v_league_table
        GROUP BY season_id, competition_id, league_rank HAVING COUNT(*) > 1""",
    "Aktuelle Kaderspieler ohne Jugendvereine": """
        SELECT DISTINCT sm.player_id FROM v_current_squad sm
        WHERE sm.player_id NOT IN (SELECT player_id FROM youth_career)""",
}


# Bekannte Fehler in transfermarkt-datasets (offizielles Ergebnis stimmt, Ereignis ist falsch zugeordnet)
KNOWN_SOURCE_ERRORS = {
    2231441,  # Nürnberg - Hoffenheim 4:2 (2012/13): Tor von Per Nilsson (Nürnberg) im Datensatz Hoffenheim zugeordnet
    2242959,  # Real Sociedad - Real Madrid 3:3 (2012/13): Tor von Sami Khedira (Real Madrid) im Datensatz Real Sociedad zugeordnet
    2251315,  # Cagliari - Pescara 1:2 (2012/13): Tor von Christian Terlizzi (Pescara) im Datensatz Cagliari zugeordnet
    2287207,  # Manchester United - Fulham 4:1 (FA Cup 2012/13): Tor von Aaron Hughes (Fulham) im Datensatz Manchester United zugeordnet
}


def main():
    con = connect()
    failed = False

    official = {int(g["game_id"]): (int(g["home_club_goals"]), int(g["away_club_goals"]))
                for g in read_csv("games")}
    # TM rechnet das Elfmeterschießen ins offizielle Ergebnis ein
    bad = [mid for mid, tm, h, a in con.execute(
        "SELECT m.match_id, m.tm_game_id, r.final_home + COALESCE(r.penalties_home, 0),"
        " r.final_away + COALESCE(r.penalties_away, 0) FROM match m"
        " JOIN v_match_result r USING (match_id) WHERE m.tm_game_id IS NOT NULL")
        if official.get(tm) != (h, a) and tm not in KNOWN_SOURCE_ERRORS]

    for label, sql in ERRORS.items():
        rows = bad if sql is None else con.execute(sql).fetchall()
        failed |= bool(rows)
        print(f"{'FEHLER' if rows else 'ok    '} {label}: {len(rows)}")
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    failed |= bool(fk)
    print(f"{'FEHLER' if fk else 'ok    '} Fremdschlüssel verletzt: {len(fk)}")

    for label, sql in HINTS.items():
        print(f"hinweis {label}: {len(con.execute(sql).fetchall())}")
    for t in ("match", "appearance", "substitution", "match_event", "player", "market_value",
              "migration_background", "youth_career"):
        print(f"  {t}: {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
