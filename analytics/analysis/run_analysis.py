import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from data_loader import ANALYTICS_DIR, load_data
from report import write_report
from statistical_analysis import analyze
from validate_data import validate
from visualize import FIGURES, visualize

OUTPUTS = ("validation.json", "statistics.json", "summary.csv", "analysis_report.md",
           *(f"figures/{name}.png" for name in FIGURES))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run(output=ANALYTICS_DIR / "reports"):
    start = perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    print("[1/5] Load and validate", flush=True)
    try:
        matches, events, meta, failures = load_data()
        quality = validate(matches, events, meta, failures)
    except Exception as error:
        write_json(output / "validation.json", {"error": str(error), "passed": 0})
        raise
    if quality["failed"]:
        write_json(output / "validation.json", quality)
        raise ValueError("Data quality checks failed: " + ", ".join(quality["failed"]))

    with TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp)
        write_json(folder / "validation.json", quality)
        print("[2/5] Compute statistics", flush=True)
        stats, matches, players = analyze(matches, events)
        write_json(folder / "statistics.json", stats)
        print("[3/5] Generate figures", flush=True)
        font = visualize(stats, matches, players, folder / "figures")
        print("[4/5] Generate report", flush=True)
        write_report(folder, meta, quality, stats, font)
        print("[5/5] Verify and publish outputs", flush=True)
        for name in OUTPUTS:
            file = folder / name
            if not file.is_file() or not file.stat().st_size:
                raise ValueError(f"Missing or empty output: {file}")
        for name in OUTPUTS:
            target = output / name
            target.parent.mkdir(exist_ok=True)
            (folder / name).replace(target)
    print(f"PASS: {quality['passed']} checks, {len(OUTPUTS)} outputs, {perf_counter() - start:.2f}s; font {font}")


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
