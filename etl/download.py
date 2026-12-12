"""Lädt die CSV-Dateien von transfermarkt-datasets (CC0) nach data/raw/."""
from common import DATASET_BASE, RAW, http_get

FILES = ["games", "game_lineups", "game_events", "players", "player_valuations",
         "clubs", "competitions"]


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        (RAW / f"{name}.csv.gz").write_bytes(http_get(f"{DATASET_BASE}/{name}.csv.gz", timeout=300))
        print(f"{name}.csv.gz geladen")


if __name__ == "__main__":
    main()
