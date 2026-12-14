"""Erzeugt Vorschläge zum Migrationshintergrund (Destatis-Definition) für die Kader der
geladenen Vereine und hängt sie an data/review/migration.csv an.

Vorschlag 'self'  : Geburtsland ungleich Vereinsland.
Vorschlag 'parent': im Vereinsland geboren, aber andere Staatsangehörigkeit laut Quelle.
Vorschlag 'none'  : kein Hinweis -> origin_country = Vereinsland; Eltern trotzdem prüfen.

Jede Zeile muss manuell geprüft werden: origin_country, basis, description und source_url
ausfüllen/korrigieren und verified=1 setzen. Nur solche Zeilen importiert import_review.py.
Bereits vorhandene Spieler in der Datei werden nicht erneut vorgeschlagen.
"""
import argparse
import csv

from common import REVIEW, connect, read_csv, same_state, scope_args, scope_sql
from import_review import FIELDS, REVIEW_FILE

QUERY = """
SELECT DISTINCT p.tm_player_id, p.full_name, p.birth_place, bc.name AS birth_country,
       rc.name AS reference_country,
       (SELECT GROUP_CONCAT(n.name, '; ') FROM player_nationality pn
          JOIN country n ON n.country_id = pn.country_id WHERE pn.player_id = p.player_id) AS citizenship
FROM {src} sm
JOIN player p  ON p.player_id = sm.player_id
JOIN club cl   ON cl.club_id = sm.club_id
JOIN country rc ON rc.country_id = cl.country_id
LEFT JOIN country bc ON bc.country_id = p.birth_country_id
WHERE 1=1{cond}
ORDER BY p.full_name
"""


def main():
    a = scope_args(argparse.ArgumentParser()).parse_args()
    src, cond, params = scope_sql(a)
    REVIEW.mkdir(parents=True, exist_ok=True)
    existing = set()
    if REVIEW_FILE.exists():
        with REVIEW_FILE.open(encoding="utf-8") as f:
            existing = {(r["tm_player_id"], r["reference_country"]) for r in csv.DictReader(f)}
    urls = {p["player_id"]: p["url"] for p in read_csv("players")}

    rows = []
    for tm_id, name, place, birth, ref, cit in connect().execute(QUERY.format(src=src, cond=cond), params):
        if (str(tm_id), ref) in existing:
            continue
        others = [c for c in (cit or "").split("; ") if c and not same_state(c, ref)]
        row = {"tm_player_id": tm_id, "player_name": name, "reference_country": ref,
               "origin_country": "", "basis": "", "description": "",
               "source_url": urls.get(str(tm_id), ""), "verified": "0"}
        if birth and not same_state(birth, ref):
            row.update(origin_country=birth, basis="self",
                       description=f"Geboren in {place + ', ' if place else ''}{birth}. PRÜFEN: "
                                   f"bei Geburt Staatsangehörigkeit {ref}?")
        elif others:
            row.update(origin_country=others[0], basis="parent",
                       description=f"Geboren in {ref}, Staatsangehörigkeit {', '.join(others)}. "
                                   f"PRÜFEN: Herkunft der Eltern belegen.")
        else:
            row.update(origin_country=ref, basis="none",
                       description=f"Kein Hinweis in Strukturdaten (geboren in {birth or ref}, nur Staatsangehörigkeit "
                                   f"{ref}). PRÜFEN: Eltern ebenfalls ohne "
                                   f"Migrationsgeschichte? Sonst basis=parent und Herkunftsland eintragen.")
        rows.append(row)

    new_file = not REVIEW_FILE.exists()
    with REVIEW_FILE.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} Vorschläge an {REVIEW_FILE} angehängt")


if __name__ == "__main__":
    main()
