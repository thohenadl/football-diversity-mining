"""Sichert die Datenbank nach data/backup/football-<Zeitstempel>.db (konsistente Kopie über die
SQLite-Backup-API, auch während andere Skripte schreiben). Behält die letzten 10 Sicherungen.

Die Datenbank ist die einzige Kopie der Recherchedaten (z.B. Jugendvereine). Vor jedem load.py,
nach jeder längeren Anreicherung und vor Migrationen sichern; Sicherungen zusätzlich extern ablegen.

  python3 etl/backup.py
"""
import sqlite3
from datetime import datetime

from common import DB_PATH, ROOT, connect

BACKUP_DIR = ROOT / "data" / "backup"
KEEP = 10


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"football-{datetime.now():%Y%m%d-%H%M%S}.db"
    src, dst = connect(), sqlite3.connect(target)
    src.backup(dst)
    dst.close()
    for old in sorted(BACKUP_DIR.glob("football-*.db"))[:-KEEP]:
        old.unlink()
    print(f"Sicherung: {target} ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
