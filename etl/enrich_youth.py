"""Ergänzt Jugendvereine (youth_career) der Kaderspieler aus der englischen Wikipedia-Infobox.
Der Artikel wird über die Transfermarkt-ID gefunden (Wikidata P2446 -> Sitelink enwiki, je 200 Spieler
eine SPARQL-Abfrage); die Artikeltexte kommen in Paketen zu 50. Spieler ohne Wikidata-Eintrag oder
ohne enwiki-Artikel werden nur mit --name-search über die Namenssuche versucht (langsam).
Das Land des Jugendvereins kommt aus Wikidata (P17); daraus ergibt sich das Ausbildungsland
(View v_player_training_country). Ein Artikel wird nur übernommen, wenn das Geburtsjahr
in der Infobox zum Spieler passt. Recherchiert werden nur Spieler ohne Jugendvereine; Fehltreffer
merkt sich data/cache/youth_miss.json und überspringt sie (erneut versuchen: --retry-misses).

  python etl/enrich_youth.py [--all-seasons] [--country Italy] [--name-search] [--retry-misses]
"""
import argparse
import json
import re
import time
import urllib.parse

from common import DB_PATH, connect, http_get, country, get_or_create, scope_args, scope_sql, source

WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
# Land je Wikipedia-Vereinsartikel; bleibt über Läufe hinweg erhalten (Arbeitscache, keine Fachdaten)
CACHE_PATH = DB_PATH.parent / "cache" / "club_country.json"
MISS_PATH = DB_PATH.parent / "cache" / "youth_miss.json"  # tm_player_id -> Grund des Fehltreffers
SPARQL = "https://query.wikidata.org/sparql"
SPARQL_CHUNK, TEXT_CHUNK = 200, 20  # 50 große Artikel je Anfrage führten zu HTTP 502


def _load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True))
    tmp.replace(path)


_country_cache = _load(CACHE_PATH)


def _save_cache():
    _save(CACHE_PATH, _country_cache)


def api(url, **params):
    params["format"] = "json"
    time.sleep(1.0 if url == WIKI_API else 0.2)  # Wikidata drosselt deutlich weniger als Wikipedia
    return json.loads(http_get(f"{url}?{urllib.parse.urlencode(params)}"))


def year_matches(text, birth_year):
    m = re.search(r"birth[ _]date[^|}]*\|\s*(?:df=\w+\|\s*|mf=\w+\|\s*)?(\d{4})", text, re.I)
    return bool(m and birth_year and int(m.group(1)) == birth_year)


def find_article(name, birth_year):
    """Namenssuche (Rückfall): gibt (Titel, Wikitext) zurück, wenn das Geburtsjahr passt."""
    hits = api(WIKI_API, action="query", list="search", srsearch=f"{name} footballer", srlimit=3)
    for hit in hits["query"]["search"]:
        page = api(WIKI_API, action="parse", page=hit["title"], prop="wikitext", redirects=1)
        text = page.get("parse", {}).get("wikitext", {}).get("*", "")
        if year_matches(text, birth_year):
            return page["parse"]["title"], text
    return None, None


def enwiki_titles(tm_ids):
    """{tm_player_id: enwiki-Titel} über Wikidata P2446, eine SPARQL-Abfrage je 200 IDs."""
    out = {}
    for i in range(0, len(tm_ids), SPARQL_CHUNK):
        q = """SELECT ?tm ?title WHERE { VALUES ?tm { %s } ?item wdt:P2446 ?tm .
          ?art schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title . }""" % \
            " ".join(f'"{t}"' for t in tm_ids[i:i + SPARQL_CHUNK])
        url = SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
        for b in json.loads(http_get(url, timeout=120))["results"]["bindings"]:
            out[b["tm"]["value"]] = b["title"]["value"]
        time.sleep(1.0)
    return out


def wikitexts(titles):
    """{angefragter Titel: (endgültiger Titel, Wikitext)}, 50 Artikel je Anfrage, Weiterleitungen aufgelöst."""
    out = {}
    for i in range(0, len(titles), TEXT_CHUNK):
        chunk = titles[i:i + TEXT_CHUNK]
        params = dict(action="query", prop="revisions", rvprop="content", rvslots="main",
                      titles="|".join(chunk), redirects=1, formatversion=2)
        pages, redirect, cont = {}, {}, {}
        while True:
            try:
                r = api(WIKI_API, **params, **cont)
            except Exception as ex:  # Paket scheitert trotz Backoff: Artikel bleiben offen, Lauf geht weiter
                print(f"  Paket {i // TEXT_CHUNK + 1} übersprungen: {ex!r}", flush=True)
                break
            q = r.get("query", {})
            for n in q.get("normalized", []) + q.get("redirects", []):
                redirect[n["from"]] = n["to"]
            for pg in q.get("pages", []):
                revs = pg.get("revisions")
                if revs:
                    pages[pg["title"]] = revs[0]["slots"]["main"]["content"]
            if "continue" not in r:
                break
            cont = r["continue"]
        for t in chunk:
            final = t
            for _ in range(3):
                final = redirect.get(final, final)
            if final in pages:
                out[t] = (final, pages[final])
        print(f"  Artikeltexte {min(i + TEXT_CHUNK, len(titles))}/{len(titles)}", flush=True)
    return out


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
        _save_cache()
    return _country_cache[title]


def entry_from(title, text):
    """{'url', 'clubs': [[Name, Land, von, bis], ...]} aus einem Artikel oder None."""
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


def store(con, pid, entry):
    src = source(con, entry["url"], "wikipedia")
    for label, land, frm, to in entry["clubs"]:
        cid = get_or_create(con, "club", {"name": label}, {"country_id": country(con, land)})
        con.execute("INSERT OR IGNORE INTO youth_career (player_id, club_id, from_year, to_year, source_id)"
                    " VALUES (?,?,?,?,?)", (pid, cid, frm, to, src))
    con.commit()


def main():
    ap = scope_args(argparse.ArgumentParser())
    ap.add_argument("--name-search", action="store_true", help="Spieler ohne enwiki-Sitelink über die Namenssuche versuchen")
    ap.add_argument("--retry-misses", action="store_true", help="gemerkte Fehltreffer erneut versuchen")
    a = ap.parse_args()
    src, cond, params = scope_sql(a)
    con = connect()
    misses = {} if a.retry_misses else _load(MISS_PATH)
    players = [r for r in con.execute("""
        SELECT DISTINCT p.player_id, CAST(p.tm_player_id AS TEXT), p.full_name, CAST(substr(p.birth_date, 1, 4) AS INTEGER)
        FROM {src} sm JOIN player p USING (player_id)
        WHERE p.player_id NOT IN (SELECT player_id FROM youth_career)""".format(src=src) + cond, params)
        if (r[1] or f"id{r[0]}") not in misses]
    print(f"{len(players)} Spieler offen", flush=True)
    titles = enwiki_titles([p[1] for p in players if p[1]])
    print(f"{len(titles)} mit enwiki-Artikel laut Wikidata", flush=True)
    texts = wikitexts(sorted(set(titles.values())))
    stats = dict(found=0, no_article=0, wrong_year=0, no_youth=0, failed=0)
    for n, (pid, tm, name, year) in enumerate(players, 1):
        key = tm or f"id{pid}"
        try:
            title, text = texts.get(titles.get(tm), (None, None))
            if text and not year_matches(text, year):
                reason, title, text = "wrong_year", None, None
            else:
                reason = "no_article" if not text else None
            if not text and a.name_search:
                title, text = find_article(name, year)
                reason = None if text else reason or "no_article"
            entry = entry_from(title, text) if text else None
        except Exception as ex:  # einzelner Fehler bricht den Lauf nicht ab; Spieler bleibt offen
            stats["failed"] += 1
            print(f"  FEHLER bei {name}: {ex!r}", flush=True)
            continue
        if not entry:
            reason = reason or "no_youth"
            stats[reason] += 1
            misses[key] = reason
            if n % 100 == 0:
                _save(MISS_PATH, misses)
            continue
        store(con, pid, entry)
        stats["found"] += 1
        if n % 100 == 0:
            print(f"  {n}/{len(players)}: {stats}", flush=True)
            _save(MISS_PATH, misses)
    _save(MISS_PATH, misses)
    print(f"{stats['found']} Spieler mit Jugendvereinen; ohne Ergebnis: {stats['no_article']} ohne Artikel, "
          f"{stats['wrong_year']} Geburtsjahr passt nicht, {stats['no_youth']} ohne Jugendvereine in der Infobox; "
          f"{stats['failed']} mit Fehler (beim nächsten Lauf erneut)")


if __name__ == "__main__":
    main()
