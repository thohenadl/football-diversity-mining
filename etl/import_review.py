"""Importiert geprüfte Daten aus data/review/: migration.csv und player_birth.csv.
Übernommen werden nur Zeilen mit verified=1 (Migration zusätzlich nur mit origin_country und source_url).
Wird von load.py automatisch aufgerufen; einzeln: python etl/import_review.py"""
import csv

from common import REVIEW, connect, country, source

REVIEW_FILE = REVIEW / "migration.csv"
FIELDS = ["tm_player_id", "player_name", "reference_country", "origin_country", "basis",
          "description", "source_url", "verified"]


BIRTH_FILE = REVIEW / "player_birth.csv"


def run_birth(con):
    """Ergänzt Geburtsort/-land und weitere Staatsangehörigkeiten aus player_birth.csv (verified=1).
    Manuelle Angaben überschreiben die Werte aus der Quelle."""
    if not BIRTH_FILE.exists():
        return 0
    n = 0
    with BIRTH_FILE.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["verified"].strip() != "1":
                continue
            pid = con.execute("SELECT player_id FROM player WHERE tm_player_id = ?", (int(r["tm_player_id"]),)).fetchone()
            if not pid:
                continue
            if r["birth_country"]:
                con.execute("UPDATE player SET birth_country_id = ? WHERE player_id = ?", (country(con, r["birth_country"]), pid[0]))
            if r.get("birth_country_today"):
                con.execute("UPDATE player SET birth_country_today_id = ? WHERE player_id = ?",
                            (country(con, r["birth_country_today"]), pid[0]))
            if r["birth_place"]:
                con.execute("UPDATE player SET birth_place = ? WHERE player_id = ?", (r["birth_place"], pid[0]))
            for c in filter(None, (x.strip() for x in r["extra_citizenship"].split(";"))):
                con.execute("INSERT OR IGNORE INTO player_nationality (player_id, country_id, is_sporting) VALUES (?,?,0)",
                            (pid[0], country(con, c)))
            n += 1
    return n


def run(con):
    run_birth(con)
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
    print(f"{run(c)} Migrationseinträge, {run_birth(c)} Geburtsangaben importiert")
    c.commit()
