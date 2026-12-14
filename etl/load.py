"""Ergänzt data/football.db inkrementell: Pflichtspiele, Aufstellungen, Wechsel, Ereignisse,
Spieler, Nationalitäten und Marktwertverlauf aus transfermarkt-datasets.

Die Datenbank wird nie gelöscht. Spiele, die schon in der DB sind (tm_game_id), werden samt
Aufstellung und Ereignissen übersprungen; neue Spiele, Spieler und Marktwerte kommen dazu.
Bestehende Werte werden nicht überschrieben (nur leere Felder ergänzt).

  python etl/load.py --club 27 --season 2024        # MVP: FC Bayern 2024/25
  python etl/load.py --league L1 --season 2024      # Stufe 2: alle Bundesliga-Vereine
  python etl/load.py --league L1 --league GB1 ...   # Stufe 3: Top-5-Ligen
"""
import argparse
import collections

from common import DATASET_HOME, DB_PATH, country, get_or_create, read_csv, source
import import_review
from migrate import ensure_schema

# Pflichtspiele: alles außer Länderspielen (Testspiele enthält der Datensatz nicht)
COMPETITION_TYPES = {"domestic_league": "Liga", "domestic_cup": "Pokal",
                     "international_cup": "International", "other": "Supercup"}
POSITION_LINES = {
    "Goalkeeper": "GK", "Centre-Back": "DEF", "Left-Back": "DEF", "Right-Back": "DEF",
    "Defensive Midfield": "MID", "Central Midfield": "MID", "Attacking Midfield": "MID",
    "Left Midfield": "MID", "Right Midfield": "MID", "Left Winger": "ATT",
    "Right Winger": "ATT", "Centre-Forward": "ATT", "Second Striker": "ATT",
}
EVENT_TYPES = {"GOAL": 1, "PENALTY_GOAL": 1, "OWN_GOAL": 1, "YELLOW": 0, "SECOND_YELLOW": 0, "RED": 0}
COMPETITION_NAMES = {  # Anzeigenamen; sonst wird der Slug aus der Quelle verwendet
    "L1": "Bundesliga", "DFB": "DFB-Pokal", "DFL": "DFL-Supercup",
    "GB1": "Premier League", "FAC": "FA Cup", "CGB": "EFL Cup", "GBCS": "FA Community Shield",
    "ES1": "LaLiga", "CDR": "Copa del Rey", "SUC": "Supercopa de España",
    "IT1": "Serie A", "CIT": "Coppa Italia", "SCI": "Supercoppa Italiana",
    "FR1": "Ligue 1", "FRCH": "Trophée des Champions",
    "CL": "UEFA Champions League",
    "UCOL": "UEFA Conference League", "ECLQ": "UEFA Conference League Qualifikation",
    "EL": "UEFA Europa League", "USC": "UEFA Super Cup",
}
TM_PUBLISHER = "transfermarkt (via transfermarkt-datasets)"


def event_code(ev):
    d = ev["description"].strip(" ,")
    if ev["type"] == "Goals":
        if "Own-goal" in d:
            return "OWN_GOAL"
        return "PENALTY_GOAL" if d.startswith("Penalty") else "GOAL"
    if d.startswith("Second yellow"):
        return "SECOND_YELLOW"
    return "RED" if d.startswith("Red card") else "YELLOW"


def as_int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None  # leer oder Platzhalter wie "-"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, required=True, help="Startjahr, z.B. 2024 für 2024/25")
    ap.add_argument("--club", action="append", default=[], help="Transfermarkt-Vereins-ID (mehrfach)")
    ap.add_argument("--league", action="append", default=[], help="Transfermarkt-Ligacode, z.B. L1 (mehrfach)")
    a = ap.parse_args()
    if not a.club and not a.league:
        ap.error("--club oder --league angeben")
    return a


def main():
    a = parse_args()
    season = str(a.season)

    # ---------- Auswahl der Spiele ----------
    all_games = [g for g in read_csv("games")
                 if g["season"] == season and g["competition_type"] in COMPETITION_TYPES]
    focus = set(a.club)
    for g in all_games:
        if g["competition_id"] in a.league:
            focus |= {g["home_club_id"], g["away_club_id"]}
    games = {g["game_id"]: g for g in all_games if focus & {g["home_club_id"], g["away_club_id"]}}
    if not games:
        raise SystemExit("Keine Spiele gefunden – Vereins-ID/Ligacode/Saison prüfen.")

    comps = {c["competition_id"]: c for c in read_csv("competitions")}
    clubs_raw = {c["club_id"]: c for c in read_csv("clubs")}

    con = ensure_schema()
    existing_games = dict(con.execute("SELECT CAST(tm_game_id AS TEXT), match_id FROM match"))

    for code, is_goal in EVENT_TYPES.items():
        get_or_create(con, "event_type", {"code": code}, {"is_goal": is_goal})
    for code, line in POSITION_LINES.items():
        get_or_create(con, "position", {"code": code}, {"name": code, "line": line})
    pos_id = dict(con.execute("SELECT code, position_id FROM position"))
    ev_id = dict(con.execute("SELECT code, event_type_id FROM event_type"))
    dataset_src = source(con, DATASET_HOME, "transfermarkt-datasets")

    season_id = get_or_create(con, "season", {"label": f"{a.season}/{(a.season + 1) % 100:02d}"},
                              {"start_date": f"{a.season}-07-01", "end_date": f"{a.season + 1}-06-30"})

    def club(tm_id, fallback_name=None):
        raw = clubs_raw.get(tm_id, {})
        dom = comps.get(raw.get("domestic_competition_id", ""), {})
        return get_or_create(con, "club", {"tm_club_id": int(tm_id)},
                             {"name": raw.get("name") or fallback_name or f"TM-Verein {tm_id}",
                              "country_id": country(con, dom.get("country_name"))})

    def competition(code):
        c = comps[code]
        ctype = get_or_create(con, "competition_type", {"name": COMPETITION_TYPES[c["type"]]})
        return get_or_create(con, "competition", {"tm_code": code},
                             {"name": COMPETITION_NAMES.get(code, c["name"].replace("-", " ").title()),
                              "competition_type_id": ctype,
                              "country_id": country(con, c["country_name"])})

    stats = collections.Counter()
    # Tore je Spiel und begünstigtem Verein (TM: club_id = begünstigter Verein, auch bei Eigentoren)
    goals = collections.Counter((e["game_id"], e["club_id"]) for e in read_csv("game_events")
                                if e["type"] == "Goals" and e["game_id"] in games)

    def special_result(g):
        """Weicht das offizielle Ergebnis von den Toren ab: bei Remis im Pokal ist es ein
        Elfmeterschießen (TM rechnet es ins Ergebnis ein), sonst eine Wertung am grünen Tisch."""
        h, a = goals[(g["game_id"], g["home_club_id"])], goals[(g["game_id"], g["away_club_id"])]
        oh, oa = int(g["home_club_goals"]), int(g["away_club_goals"])
        if (h, a) == (oh, oa):
            return None, None, None, None
        if h == a and g["competition_type"] != "domestic_league" and oh - h >= 0 and oa - a >= 0:
            stats["Elfmeterschießen"] += 1
            return oh - h, oa - a, None, None
        stats["Wertung am grünen Tisch"] += 1
        return None, None, oh, oa

    # ---------- Spiele ----------
    match_id, club_id = {}, {}
    new_games = set()
    for gid, g in sorted(games.items(), key=lambda kv: kv[1]["date"]):
        for side in ("home", "away"):
            tm = g[f"{side}_club_id"]
            club_id[tm] = club(tm, g[f"{side}_club_name"])
        comp_id = competition(g["competition_id"])
        if COMPETITION_TYPES[comps[g["competition_id"]]["type"]] == "Liga":
            for side in ("home", "away"):
                con.execute("INSERT OR IGNORE INTO league_membership VALUES (?,?,?)",
                            (club_id[g[f"{side}_club_id"]], season_id, comp_id))
        if gid in existing_games:  # schon geladen: Spiel, Aufstellung und Ereignisse bleiben unverändert
            match_id[gid] = existing_games[gid]
            continue
        new_games.add(gid)
        match_id[gid] = con.execute(
            "INSERT INTO match (season_id, competition_id, round, kickoff, home_club_id, away_club_id,"
            " venue, penalties_home, penalties_away, awarded_home, awarded_away, tm_game_id, source_id)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (season_id, comp_id, g["round"], g["date"], club_id[g["home_club_id"]],
             club_id[g["away_club_id"]], g["stadium"] or None, *special_result(g), int(gid),
             source(con, g["url"], TM_PUBLISHER))).lastrowid

    # ---------- Spieler ----------
    players_raw = {p["player_id"]: p for p in read_csv("players")}
    player_id = {}

    def player(tm_id, fallback_name=None):
        if tm_id not in player_id:
            p = players_raw.get(tm_id, {})
            pid = get_or_create(con, "player", {"tm_player_id": int(tm_id)}, {
                "full_name": p.get("name") or fallback_name or f"TM-Spieler {tm_id}",
                "birth_date": (p.get("date_of_birth") or "")[:10] or None,
                "birth_place": p.get("city_of_birth"),
                "birth_country_id": country(con, p.get("country_of_birth"))})
            if p.get("country_of_citizenship"):
                # Transfermarkt führt als erste Staatsangehörigkeit die Verbandsnationalität
                # (für die der Spieler spielt bzw. spielberechtigt ist) -> is_sporting = 1
                con.execute("INSERT OR IGNORE INTO player_nationality (player_id, country_id, is_sporting)"
                            " VALUES (?,?,1)",
                            (pid, country(con, p["country_of_citizenship"])))
            player_id[tm_id] = pid
        return player_id[tm_id]

    # ---------- Aufstellungen ----------
    app_id = {}  # (game_id, tm_player_id) -> appearance_id
    for l in read_csv("game_lineups"):
        gid = l["game_id"]
        if gid not in new_games:
            continue
        key = (gid, l["player_id"])
        if key in app_id:
            stats["doppelte Aufstellungszeile ignoriert"] += 1
            continue
        if l["club_id"] not in club_id:
            club_id[l["club_id"]] = club(l["club_id"])
        app_id[key] = con.execute(
            "INSERT INTO appearance (match_id, player_id, club_id, is_starter, position_id, shirt_number)"
            " VALUES (?,?,?,?,?,?)",
            (match_id[gid], player(l["player_id"], l["player_name"]), club_id[l["club_id"]],
             int(l["type"] == "starting_lineup"), pos_id.get(l["position"]), as_int(l["number"]))).lastrowid

    def appearance(gid, tm_player, tm_club):
        """Appearance holen; fehlt der Spieler in der Aufstellung, wird er als Einwechsler ergänzt."""
        key = (gid, tm_player)
        if key not in app_id:
            stats["Appearance aus Ereignis ergänzt"] += 1
            if tm_club not in club_id:
                club_id[tm_club] = club(tm_club)
            app_id[key] = con.execute(
                "INSERT INTO appearance (match_id, player_id, club_id, is_starter) VALUES (?,?,?,0)",
                (match_id[gid], player(tm_player), club_id[tm_club])).lastrowid
        return app_id[key]

    # ---------- Ereignisse ----------
    for e in read_csv("game_events"):
        gid = e["game_id"]
        if gid not in new_games or not e["player_id"]:
            continue
        minute = as_int(e["minute"])
        if e["type"] == "Substitutions":
            if not e["player_in_id"]:
                stats["Wechsel ohne Einwechselspieler übersprungen"] += 1
                continue
            off, on = appearance(gid, e["player_id"], e["club_id"]), appearance(gid, e["player_in_id"], e["club_id"])
            # Quellfehler: Spieler für sich selbst eingewechselt oder zweimal eingewechselt
            if off == on or con.execute("SELECT 1 FROM substitution WHERE player_on_app_id = ?", (on,)).fetchone():
                stats["Fehlerhafter Wechsel in der Quelle übersprungen"] += 1
                continue
            con.execute(
                "INSERT INTO substitution (match_id, minute, player_off_app_id, player_on_app_id)"
                " VALUES (?,?,?,?)", (match_id[gid], minute, off, on))
        elif e["type"] in ("Goals", "Cards"):
            code = event_code(e)
            # Eigentor: der Torschütze spielt für den Gegner des begünstigten Vereins
            g = games[gid]
            scorer_club = e["club_id"]
            if code == "OWN_GOAL" and (gid, e["player_id"]) not in app_id:
                scorer_club = g["away_club_id"] if e["club_id"] == g["home_club_id"] else g["home_club_id"]
            assist = None
            if e["player_assist_id"] and code != "OWN_GOAL":
                assist = appearance(gid, e["player_assist_id"], e["club_id"])
            con.execute(
                "INSERT INTO match_event (match_id, event_type_id, minute, appearance_id, assist_app_id)"
                " VALUES (?,?,?,?,?)",
                (match_id[gid], ev_id[code], minute, appearance(gid, e["player_id"], scorer_club), assist))
            stats[code] += 1

    # ---------- Kader der Fokus-Vereine ----------
    focus_ids = [club_id[c] for c in focus if c in club_id]
    con.execute(f"""
        INSERT OR IGNORE INTO squad_membership (player_id, club_id, season_id, shirt_number)
        SELECT a.player_id, a.club_id, ?,
               (SELECT a2.shirt_number FROM appearance a2 JOIN match m2 ON m2.match_id = a2.match_id
                WHERE a2.player_id = a.player_id AND a2.club_id = a.club_id AND m2.season_id = ?
                  AND a2.shirt_number IS NOT NULL
                GROUP BY a2.shirt_number ORDER BY COUNT(*) DESC LIMIT 1)
        FROM appearance a JOIN match m ON m.match_id = a.match_id
        WHERE m.season_id = ? AND a.club_id IN ({','.join('?' * len(focus_ids))})
        GROUP BY a.player_id, a.club_id""", (season_id, season_id, season_id, *focus_ids))

    # ---------- Marktwertverlauf (gesamte Karriere), für alle Spieler der DB ----------
    player_id.update({str(t): p for t, p in con.execute("SELECT tm_player_id, player_id FROM player")})
    before = con.execute("SELECT COUNT(*) FROM market_value").fetchone()[0]
    for v in read_csv("player_valuations"):
        if v["player_id"] not in player_id:
            continue
        vclub = None
        if v["current_club_id"]:
            if v["current_club_id"] not in club_id:
                club_id[v["current_club_id"]] = club(v["current_club_id"], v["current_club_name"])
            vclub = club_id[v["current_club_id"]]
        con.execute("INSERT OR IGNORE INTO market_value (player_id, valued_on, value_eur, club_id, source_id)"
                    " VALUES (?,?,?,?,?)",
                    (player_id[v["player_id"]], v["date"][:10], as_int(v["market_value_in_eur"]),
                     vclub, dataset_src))
    stats["Marktwerte neu"] = con.execute("SELECT COUNT(*) FROM market_value").fetchone()[0] - before

    con.commit()
    stats["Migrationseinträge aus Review"] = import_review.run(con)
    con.commit()

    print(f"{len(match_id)} Spiele ausgewählt, davon {len(new_games)} neu; {len(app_id)} neue Appearances -> {DB_PATH}")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
