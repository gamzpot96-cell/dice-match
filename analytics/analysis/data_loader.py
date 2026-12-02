import json
from pathlib import Path

import pandas as pd


ANALYTICS_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ANALYTICS_DIR / "output" / "step23-main"


def load_data(data_dir=DEFAULT_DATA_DIR):
    data_dir = Path(data_dir)

    required_files = [
        "matches.csv",
        "dice_events.csv",
        "metadata.json",
        "failures.json",
    ]

    for filename in required_files:
        file_path = data_dir / filename

        if not file_path.is_file():
            raise FileNotFoundError(file_path)

    matches = pd.read_csv(data_dir / "matches.csv")
    events = pd.read_csv(data_dir / "dice_events.csv")

    with (data_dir / "metadata.json").open(
        encoding="utf-8"
    ) as file:
        metadata = json.load(file)

    with (data_dir / "failures.json").open(
        encoding="utf-8"
    ) as file:
        failures = json.load(file)

    return matches, events, metadata, failures


if __name__ == "__main__":
    matches, events, metadata, failures = load_data()

    print("[DATA DIRECTORY]", DEFAULT_DATA_DIR)
    print("[MATCHES]", matches.shape)
    print("[EVENTS]", events.shape)
    print("[FAILED MATCHES]", len(failures))
    print("[BASE SEED]", metadata["baseSeed"])
    print("[GIT COMMIT]", metadata["gitCommit"])

    print("\n[MATCH COLUMNS]")
    print(matches.dtypes.to_string())

    print("\n[EVENT COLUMNS]")
    print(events.dtypes.to_string())

    print("\n[EVENT TYPES]")
    print(events["event_type"].value_counts().to_string())

    print("\n[PASS] Data loaded successfully")
