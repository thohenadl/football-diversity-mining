"""Bundesliga-Saisons vor 2012/13 aus OpenLigaDB (api.openligadb.de, frei nutzbar) laden.

Lädt Spiele, offizielles Ergebnis (match_score) und, wo vorhanden, Torschützen (ab 2009/10).
Vereine: über Wikidata (P7223, Transfermarkt-Vereins-ID), sonst über den Namen bestehender Vereine.
Torschützen (nur Nachname + OpenLigaDB-ID) werden mit dem Transfermarkt-Datensatz abgeglichen:
Spieler mit Marktwert in der Saison und gleichem Nachnamen; bei mehreren entscheidet der historische
Vereinsname. Ergebnis in openligadb_player; ohne eindeutigen Treffer entsteht ein eigener Spieler.
Rohdaten liegen in data/raw/openligadb/. Inkrementell: vorhandene Spiele werden übersprungen.
Aufruf: python3 etl/load_openligadb.py --season 2006 [--season 2007 ...]
"""
import argparse
import collections
import json
import sys
import unicodedata
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RAW, connect, get_or_create, http_get, read_csv, source
from migrate import ensure_schema
import import_review

API = "https://api.openligadb.de"
OL_RAW = RAW / "openligadb"
PUBLISHER = "openligadb"
# Füllwörter in Vereinsnamen, die für den Abgleich nichts aussagen
STOP = {"fc", "sv", "vfl", "vfb", "tsg", "sc", "1", "bv", "borussia", "fsv", "dsc", "hsv", "ev", "e", "v",
        "1899", "04", "05", "09", "de", "the"}


def fetch_season(season):
    """Saison aus dem Rohdatenordner oder von der API (abgeschlossene Saisons ändern sich nicht)."""
    OL_RAW.mkdir(parents=True, exist_ok=True)
    f = OL_RAW / f"bl1_{season}.json"
    if not f.exists():
        f.write_bytes(http_get(f"{API}/getmatchdata/bl1/{season}"))
    return json.loads(f.read_text(encoding="utf-8"))


def tm_club_ids(qids):
    """Wikidata-QID -> Transfermarkt-Vereins-ID (P7223)."""
    if not qids:
        return {}
    q = "SELECT ?item ?tm WHERE { VALUES ?item { %s } ?item wdt:P7223 ?tm . }" % " ".join(f"wd:{x}" for x in qids)
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"})
    out = {}
    for b in json.loads(http_get(url, timeout=120))["results"]["bindings"]:
        if b["tm"]["value"].isdigit():
            out.setdefault(b["item"]["value"].rsplit("/", 1)[-1], int(b["tm"]["value"]))
    return out


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("-", " ").replace(".", " ").split())


def words(s):
    return set(norm(s).split()) - STOP


def name_keys(p):
    """Schlüssel eines Transfermarkt-Spielers: Nachname, voller Name, Initiale + Nachname."""
    last, first = norm(p["last_name"]), norm(p["first_name"])
    keys = {last, norm(p["name"])}
    if first and last:
        keys.add(f"{first[0]} {last}")
    return keys - {""}


def final_score(m):
    r = [x for x in m["matchResults"] if x["resultTypeID"] == 2] or \
        sorted(m["matchResults"], key=lambda x: -x["resultOrderID"])[:1]
    return (r[0]["pointsTeam1"], r[0]["pointsTeam2"]) if r else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, action="append", required=True, help="Startjahr, z.B. 2006")
    a = ap.parse_args()
    ensure_schema()
    con = connect()
    stats = collections.Counter()
    ol_src = source(con, API, PUBLISHER)
    l1 = con.execute("SELECT competition_id FROM competition WHERE tm_code = 'L1'").fetchone()[0]
    germany = con.execute("SELECT country_id FROM country WHERE name = 'Germany'").fetchone()[0]
    ev = dict(con.execute("SELECT code, event_type_id FROM event_type"))
    clubs_raw = {c["club_id"]: c for c in read_csv("clubs")}

    # Kandidaten: Spieler mit Marktwert in der Saison. current_club_id in player_valuations ist der
    # HEUTIGE Verein des Spielers; historisch ist nur current_club_name.
    players_raw = {p["player_id"]: p for p in read_csv("players")}
    seasons = set(a.season)
    cand = collections.defaultdict(lambda: collections.defaultdict(set))   # Saison -> Schlüssel -> {tm}
    club_names = collections.defaultdict(set)                             # (tm, Saison) -> Vereinsnamen
    for v in read_csv("player_valuations"):
        y, mth = int(v["date"][:4]), int(v["date"][5:7])
        s = y if mth >= 7 else y - 1
        p = players_raw.get(v["player_id"])
        if p:  # Marktwerte sind lückenhaft: auch die Nachbarsaisons zählen
            for s2 in {s - 1, s, s + 1} & seasons:
                club_names[(v["player_id"], s2)].add(v["current_club_name"])
                for key in name_keys(p):
                    cand[s2][key].add(v["player_id"])

    for season in a.season:
        # nur Spieltage; Relegation ist ein eigener Wettbewerb und gehört nicht zur Ligatabelle
        data = [m for m in fetch_season(season) if m["matchIsFinished"] and "Spieltag" in m["group"]["groupName"]]
        season_id = get_or_create(con, "season", {"label": f"{season}/{(season + 1) % 100:02d}"},
                                  {"start_date": f"{season}-07-01", "end_date": f"{season + 1}-06-30"})

        # ---------- Vereine ----------
        teams = {t["teamId"]: t for m in data for t in (m["team1"], m["team2"])}
        known = dict(con.execute("SELECT ol_team_id, club_id FROM openligadb_club"))
        todo = {tid: t for tid, t in teams.items() if tid not in known}
        tm_ids = tm_club_ids({t["wikidataId"] for t in todo.values() if t.get("wikidataId")})
        for tid, t in todo.items():
            tm = tm_ids.get(t.get("wikidataId"))
            if tm:
                cid = get_or_create(con, "club", {"tm_club_id": tm},
                                    {"name": clubs_raw.get(str(tm), {}).get("name") or t["teamName"],
                                     "country_id": germany})
            else:
                # Fallback: deutscher Transfermarkt-Verein mit passendem Namen (ohne Reserve-/Jugendteams)
                hit = [k for k, c in clubs_raw.items() if c["domestic_competition_id"] == "L1"
                       and words(c["name"]) & words(t["teamName"])
                       and not {"ii", "u17", "u19", "u21", "u23"} & set(norm(c["name"]).split())]
                if len(hit) == 1:
                    cid = get_or_create(con, "club", {"tm_club_id": int(hit[0])},
                                        {"name": clubs_raw[hit[0]]["name"], "country_id": germany})
                    stats["Verein über Namen zugeordnet"] += 1
                else:
                    cid = get_or_create(con, "club", {"name": t["teamName"]}, {"country_id": germany})
                    stats["Verein ohne Transfermarkt-ID"] += 1
            con.execute("INSERT INTO openligadb_club (ol_team_id, club_id) VALUES (?,?)", (tid, cid))
            known[tid] = cid
        for tid in teams:
            con.execute("INSERT OR IGNORE INTO league_membership (club_id, season_id, competition_id) VALUES (?,?,?)",
                        (known[tid], season_id, l1))
        club_label = dict(con.execute("SELECT club_id, name FROM club"))
        ol_label = {known[t]: teams[t]["teamName"] for t in teams}

        # ---------- Spielerabgleich ----------
        ol_players = dict(con.execute("SELECT ol_player_id, player_id FROM openligadb_player"))

        def scorer(gid, name, cid):
            if gid in ol_players:
                return ol_players[gid]
            hits = set(cand[season].get(norm(name), set()))
            if len(hits) > 1:  # mehrere gleichnamige Spieler: historischer Verein entscheidet
                want = words(club_label.get(cid, "")) | words(ol_label.get(cid, ""))
                hits = {t for t in hits if any(want & words(n) for n in club_names[(t, season)])}
            if len(hits) == 1:
                p = players_raw[hits.pop()]
                pid = get_or_create(con, "player", {"tm_player_id": int(p["player_id"])},
                                    {"full_name": p["name"], "birth_date": (p["date_of_birth"] or "")[:10] or None,
                                     "birth_place": p["city_of_birth"] or None})
                method = "verein_nachname"
            else:
                pid = con.execute("INSERT INTO player (full_name) VALUES (?)", (name,)).lastrowid
                method = "ohne_treffer"
            con.execute("INSERT INTO openligadb_player (ol_player_id, ol_name, player_id, match_method)"
                        " VALUES (?,?,?,?)", (gid, name, pid, method))
            stats[f"Spieler {method}"] += 1
            ol_players[gid] = pid
            return pid

        # ---------- Spiele und Tore ----------
        done = {r[0] for r in con.execute("SELECT ol_match_id FROM openligadb_match")}
        for m in data:
            if m["matchID"] in done:
                continue
            home, away = known[m["team1"]["teamId"]], known[m["team2"]["teamId"]]
            mid = con.execute(
                "INSERT INTO match (season_id, competition_id, round, kickoff, home_club_id, away_club_id, source_id)"
                " VALUES (?,?,?,?,?,?,?)",
                (season_id, l1, m["group"]["groupName"], m["matchDateTime"], home, away, ol_src)).lastrowid
            con.execute("INSERT INTO openligadb_match (ol_match_id, match_id) VALUES (?,?)", (m["matchID"], mid))
            sc = final_score(m)
            if sc:
                con.execute("INSERT INTO match_score (match_id, home_goals, away_goals) VALUES (?,?,?)", (mid, *sc))
            stats["Spiele"] += 1
            apps = {}
            for g in m["goals"]:
                if not g.get("goalGetterID") or not (g.get("goalGetterName") or "").strip():
                    stats["Tor ohne Torschütze"] += 1
                    continue
                benefit = known.get(g["scoringTeamId"])
                if benefit not in (home, away):
                    stats["Tor ohne Vereinszuordnung"] += 1
                    continue
                club = (away if benefit == home else home) if g["isOwnGoal"] else benefit
                pid = scorer(g["goalGetterID"], g["goalGetterName"].strip(), club)
                if pid not in apps:
                    apps[pid] = con.execute(
                        "INSERT INTO appearance (match_id, player_id, club_id, is_starter) VALUES (?,?,?,0)",
                        (mid, pid, club)).lastrowid
                code = "OWN_GOAL" if g["isOwnGoal"] else "PENALTY_GOAL" if g["isPenalty"] else "GOAL"
                con.execute("INSERT INTO match_event (match_id, event_type_id, minute, appearance_id) VALUES (?,?,?,?)",
                            (mid, ev[code], g["matchMinute"] or 0, apps[pid]))
                stats[code] += 1
        con.commit()
        print(f"== {season}/{(season + 1) % 100:02d}", flush=True)
    import_review.run(con)
    con.commit()
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
