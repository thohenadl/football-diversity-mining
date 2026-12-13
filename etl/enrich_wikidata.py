"""Wikidata-Sammelabfrage: Geburtsdaten, Staatsbürgerschaften und Eltern-Staatsbürgerschaften der Kaderspieler.

Quelle: Wikidata Query Service (SPARQL), Zuordnung über die Transfermarkt-Spieler-ID (P2446).
Eine Abfrage je 200 Spieler statt einer Anfrage je Wikipedia-Seite.
Ziel: data/review/wikidata_birth.csv (nur Recherchehilfe, schreibt nicht in die DB).
Aufruf: python3 etl/enrich_wikidata.py [--country Italy]   (Land der Fokus-Vereine, Standard: alle)
"""
import argparse
import csv
import json
import sys
import time
import urllib.parse

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import REVIEW, COUNTRY_ALIASES, connect, http_get

ENDPOINT = "https://query.wikidata.org/sparql"
OUT = REVIEW / "wikidata_birth.csv"
CHUNK = 200

QUERY = """
SELECT ?tm ?item ?placeLabel ?pcLabel ?citLabel ?fcitLabel ?mcitLabel WHERE {
  VALUES ?tm { %s }
  ?item wdt:P2446 ?tm .
  OPTIONAL { ?item wdt:P19 ?place . OPTIONAL { ?place wdt:P17 ?pc . } }
  OPTIONAL { ?item wdt:P27 ?cit . }
  OPTIONAL { ?item wdt:P22/wdt:P27 ?fcit . }
  OPTIONAL { ?item wdt:P25/wdt:P27 ?mcit . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""


def norm(name):
    return COUNTRY_ALIASES.get(name, name) if name else ""


def fetch(tm_ids):
    q = QUERY % " ".join(f'"{i}"' for i in tm_ids)
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
    return json.loads(http_get(url, timeout=120))["results"]["bindings"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", help="nur Kader von Vereinen dieses Landes")
    a = ap.parse_args()
    con = connect()
    sql = """SELECT DISTINCT p.tm_player_id, COALESCE(p.known_as, p.full_name), bc.name,
                    (SELECT group_concat(c.name, ';') FROM player_nationality pn JOIN country c USING (country_id)
                     WHERE pn.player_id = p.player_id)
             FROM squad_membership sm JOIN player p USING (player_id) JOIN club cl USING (club_id)
             LEFT JOIN country cc ON cc.country_id = cl.country_id
             LEFT JOIN country bc ON bc.country_id = p.birth_country_id
             WHERE p.tm_player_id IS NOT NULL""" + (" AND cc.name = ?" if a.country else "")
    players = {str(r[0]): r[1:] for r in con.execute(sql, (a.country,) if a.country else ())}
    data = {}
    ids = sorted(players)
    for i in range(0, len(ids), CHUNK):
        for b in fetch(ids[i:i + CHUNK]):
            d = data.setdefault(b["tm"]["value"], {"qid": b["item"]["value"].rsplit("/", 1)[-1],
                                                   "place": set(), "pc": set(), "cit": set(), "f": set(), "m": set()})
            for key, col in (("placeLabel", "place"), ("pcLabel", "pc"), ("citLabel", "cit"),
                             ("fcitLabel", "f"), ("mcitLabel", "m")):
                if key in b:
                    d[col].add(norm(b[key]["value"]) if col != "place" else b[key]["value"])
        print(f"  {min(i + CHUNK, len(ids))}/{len(ids)} abgefragt")
        time.sleep(1)
    j = lambda s: ";".join(sorted(s))
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tm_player_id", "player_name", "wikidata_id", "birth_place", "birth_place_country",
                    "citizenships_wikidata", "father_citizenship", "mother_citizenship",
                    "birth_country_db", "citizenships_db", "source_url"])
        for tm in ids:
            name, bc, nat = players[tm]
            d = data.get(tm)
            if not d:
                w.writerow([tm, name, "", "", "", "", "", "", bc or "", nat or "", ""])
                continue
            w.writerow([tm, name, d["qid"], j(d["place"]), j(d["pc"]), j(d["cit"]), j(d["f"]), j(d["m"]),
                        bc or "", nat or "", f"https://www.wikidata.org/wiki/{d['qid']}"])
    found = sum(1 for t in ids if t in data)
    print(f"{found}/{len(ids)} Spieler in Wikidata gefunden -> {OUT.relative_to(REVIEW.parent.parent)}")


if __name__ == "__main__":
    main()
