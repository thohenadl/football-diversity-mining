"""Schema-Verwaltung für die persistente Datenbank.

- Neue Datenbank: db/schema.sql anlegen, alle Migrationen als angewendet markieren.
- Bestehende Datenbank: noch nicht angewendete Dateien aus db/migrations/ in Namensreihenfolge ausführen.

Jede Schemaänderung kommt in beide Dateien: in schema.sql (Stand für neue DBs) und als Migration
db/migrations/NNN_<beschreibung>.sql (Weg für bestehende DBs).

  python3 etl/migrate.py      # bestehende DB auf den aktuellen Stand bringen
"""
from common import DB_PATH, ROOT, SCHEMA, connect, now

MIGRATIONS = ROOT / "db" / "migrations"


def _files():
    return sorted(MIGRATIONS.glob("*.sql"))


def ensure_schema():
    """Gibt eine Verbindung zur DB auf aktuellem Schema-Stand zurück."""
    new = not DB_PATH.exists()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    if new:
        con.executescript(SCHEMA.read_text())
        con.executemany("INSERT INTO schema_migration VALUES (?, ?)", [(f.name, now()) for f in _files()])
        con.commit()
        print(f"Neue Datenbank angelegt: {DB_PATH}")
        return con
    con.execute("CREATE TABLE IF NOT EXISTS schema_migration (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    done = {r[0] for r in con.execute("SELECT version FROM schema_migration")}
    for f in _files():
        if f.name not in done:
            con.executescript(f.read_text())
            con.execute("INSERT INTO schema_migration VALUES (?, ?)", (f.name, now()))
            con.commit()
            print(f"Migration angewendet: {f.name}")
    return con


if __name__ == "__main__":
    ensure_schema()
    print("Schema aktuell.")
