"""Importiert geprüfte Migrationseinträge aus data/review/migration.csv.
Übernommen werden nur Zeilen mit verified=1, origin_country und source_url.
Wird von load.py automatisch aufgerufen; einzeln: python etl/import_review.py"""
import csv

from common import REVIEW, connect, country, source

REVIEW_FILE = REVIEW / "migration.csv"
FIELDS = ["tm_player_id", "player_name", "reference_country", "origin_country", "basis",
          "description", "source_url", "verified"]


def run(con):
    if not REVIEW_FILE.exists():
        return 0
    con.execute("DELETE FROM migration_background")
    n = 0
    with REVIEW_FILE.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["verified"].strip() != "1" or not r["origin_country"] or not r["source_url"]:
                continue
            pid = con.execute("SELECT player_id FROM player WHERE tm_player_id = ?",
                              (int(r["tm_player_id"]),)).fetchone()
            if not pid:
                continue  # Spieler (noch) nicht geladen
            con.execute(
                "INSERT OR REPLACE INTO migration_background (player_id, reference_country_id,"
                " origin_country_id, basis, description, source_id, verified) VALUES (?,?,?,?,?,?,1)",
                (pid[0], country(con, r["reference_country"]), country(con, r["origin_country"]),
                 r["basis"], r["description"], source(con, r["source_url"], None)))
            n += 1
    return n


if __name__ == "__main__":
    c = connect()
    print(f"{run(c)} Einträge importiert")
    c.commit()
