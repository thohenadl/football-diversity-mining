"""Ergänzt Jugendvereine (youth_career) der Kaderspieler aus der englischen Wikipedia-Infobox.
Das Land des Jugendvereins kommt aus Wikidata (P17); daraus ergibt sich das Ausbildungsland
(View v_player_training_country). Ein Artikel wird nur übernommen, wenn das Geburtsjahr
in der Infobox zum Spieler passt. Ergebnisse landen in data/cache/youth.json; nach einem neuen
load.py werden gecachte Spieler ohne Web-Anfrage wieder eingetragen.

  python etl/enrich_youth.py
"""
import json
import re
import time
import urllib.parse

from common import ROOT, connect, http_get, country, get_or_create, source

WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
_country_cache = {}
CACHE = ROOT / "data" / "cache" / "youth.json"  # Ergebnisse je tm_player_id; spart Wikipedia-Anfragen nach load.py


def api(url, **params):
    params["format"] = "json"
    time.sleep(1.0)
    return json.loads(http_get(f"{url}?{urllib.parse.urlencode(params)}"))


def find_article(name, birth_year):
    """Sucht den Wikipedia-Artikel und gibt (Titel, Wikitext) zurück, wenn das Geburtsjahr passt."""
    hits = api(WIKI_API, action="query", list="search", srsearch=f"{name} footballer", srlimit=3)
    for hit in hits["query"]["search"]:
        page = api(WIKI_API, action="parse", page=hit["title"], prop="wikitext", redirects=1)
        text = page.get("parse", {}).get("wikitext", {}).get("*", "")
        m = re.search(r"birth[ _]date[^|}]*\|\s*(?:df=\w+\|\s*|mf=\w+\|\s*)?(\d{4})", text, re.I)
        if m and birth_year and int(m.group(1)) == birth_year:
            return page["parse"]["title"], text
    return None, None


def youth_clubs(wikitext):
    """[(Linkziel, Anzeigename, von, bis)] aus youth(_)clubsN / youth(_)yearsN der Infobox."""
    # Infobox-Felder heißen je nach Artikel youthclubs1 oder youth_clubs1
    fields = {f"youth{kind}{n}": v for kind, n, v in re.findall(
        r"\|\s*youth_?(clubs|years)(\d+)\s*=\s*((?:\[\[[^\]]*\]\]|\{\{[^}]*\}\}|[^\n|])*)", wikitext)}
    out = []
    for i in range(1, 20):
        raw = fields.get(f"youthclubs{i}")
        if not raw:
            continue
        link = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", raw)
        target, label = (link.group(1), link.group(2) or link.group(1)) if link else (None, raw.strip())
        label = re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", label).strip()
        years = [int(y) for y in re.findall(r"\d{4}", fields.get(f"youthyears{i}", ""))]
        if label:
            out.append((target, label, years[0] if years else None, years[1] if len(years) > 1 else None))
    return out


def _claim_ids(claims, prop):
    values = (c["mainsnak"].get("datavalue", {}).get("value") for c in claims.get(prop, []))
    return [v["id"] for v in values if isinstance(v, dict) and "id" in v]


UK = "Q145"
UK_NATIONS = {"Q21": "England", "Q22": "Scotland", "Q25": "Wales", "Q26": "Northern Ireland"}


def uk_nation(claims, depth=6):
    """Im Fußball zählen die Landesteile: über Ort, Sitz, Stadion und Mutterverein aufwärts laufen,
    bis England/Scotland/Wales/Northern Ireland erreicht ist."""
    def nexts(c):  # liegt in, Sitz, Stadion, Teil von, Mutterorganisation
        return [q for p in ("P131", "P159", "P115", "P361", "P749") for q in _claim_ids(c, p)]

    frontier = nexts(claims)
    seen = set()
    for _ in range(depth):
        frontier = [q for q in frontier if q and q not in seen][:5]
        if not frontier:
            break
        for q in frontier:
            if q in UK_NATIONS:
                return UK_NATIONS[q]
        seen.update(frontier)
        ents = api(WIKIDATA_API, action="wbgetentities", ids="|".join(frontier), props="claims")["entities"]
        frontier = [q for e in ents.values() for q in nexts(e.get("claims", {}))]
    return "United Kingdom"


def club_country(title):
    """Land eines Vereins über Wikidata P17 (englisches Label). Akademien/Reserveteams haben oft
    kein P17 – dann wird der Mutterverein über P361 (Teil von) bzw. P749 (Mutterorganisation) genutzt."""
    if not title:
        return None
    if title not in _country_cache:
        # Wikidata-ID über Wikipedia auflösen (folgt Weiterleitungen, z.B. bei Akademie-Artikeln)
        pages = api(WIKI_API, action="query", titles=title.split("#")[0], redirects=1, prop="pageprops",
                    ppprop="wikibase_item").get("query", {}).get("pages", {})  # leer bei ungültigem Titel
        item = next(iter(pages.values()), {}).get("pageprops", {}).get("wikibase_item")
        claims = {}
        if item:
            ent = api(WIKIDATA_API, action="wbgetentities", ids=item, props="claims")
            claims = ent["entities"][item].get("claims", {})
        country_ids = _claim_ids(claims, "P17")
        if not country_ids:
            parents = _claim_ids(claims, "P361") + _claim_ids(claims, "P749")
            if parents:
                pent = api(WIKIDATA_API, action="wbgetentities", ids=parents[0], props="claims")
                country_ids = _claim_ids(pent["entities"][parents[0]].get("claims", {}), "P17")
        name = None
        if country_ids and country_ids[0] == UK:
            name = uk_nation(claims)
        elif country_ids:
            qid = country_ids[0]
            lab = api(WIKIDATA_API, action="wbgetentities", ids=qid, props="labels", languages="en")
            name = lab["entities"][qid]["labels"].get("en", {}).get("value")
        # Letzte Stufe für Akademie-/Reserve-Artikel ohne Bezug: Mutterverein aus dem Titel,
        # z.B. 'Southampton F.C. Under-21s and Academy' -> 'Southampton F.C.'
        parent = re.match(r"^(.+?\s+F\.?C\.?)(?=\s)", title)
        if name in (None, "United Kingdom") and parent and parent.group(1) != title:
            name = club_country(parent.group(1)) or name
        _country_cache[title] = name
    return _country_cache[title]


def load_cache():
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def save_cache(cache):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    tmp.replace(CACHE)


def lookup(name, year):
    """Recherchiert einen Spieler: {'url', 'clubs': [[Name, Land, von, bis], ...]} oder None."""
    title, text = find_article(name, year)
    clubs = youth_clubs(text) if text else []
    if not clubs:
        return None
    out = []
    for target, label, frm, to in clubs:
        try:
            land = club_country(target)
        except Exception as ex:
            print(f"  Land unbekannt für {label}: {ex!r}", flush=True)
            land = None
        out.append([label, land, frm, to])
    return {"url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}", "clubs": out}


def main():
    con = connect()
    cache = load_cache()
    players = con.execute("""
        SELECT DISTINCT p.player_id, p.tm_player_id, p.full_name, CAST(substr(p.birth_date, 1, 4) AS INTEGER)
        FROM squad_membership sm JOIN player p USING (player_id)
        WHERE p.player_id NOT IN (SELECT player_id FROM youth_career)""").fetchall()
    found = missing = failed = cached = 0
    for pid, tm_id, name, year in players:
        entry = cache.get(str(tm_id))
        if entry:
            cached += 1
        else:
            try:
                entry = lookup(name, year)
            except Exception as ex:  # einzelner Fehler bricht den Lauf nicht ab; Spieler bleibt offen
                failed += 1
                print(f"  FEHLER bei {name}: {ex!r}", flush=True)
                continue
            if not entry:
                missing += 1
                print(f"  ohne Ergebnis: {name}", flush=True)
                continue
            cache[str(tm_id)] = entry
            save_cache(cache)
            found += 1
        src = source(con, entry["url"], "wikipedia")
        for label, land, frm, to in entry["clubs"]:
            cid = get_or_create(con, "club", {"name": label}, {"country_id": country(con, land)})
            con.execute("INSERT OR IGNORE INTO youth_career (player_id, club_id, from_year, to_year, source_id)"
                        " VALUES (?,?,?,?,?)", (pid, cid, frm, to, src))
        con.commit()
    print(f"{found} neu recherchiert, {cached} aus Cache, {missing} ohne Ergebnis, "
          f"{failed} mit Fehler (beim nächsten Lauf erneut)")


if __name__ == "__main__":
    main()
