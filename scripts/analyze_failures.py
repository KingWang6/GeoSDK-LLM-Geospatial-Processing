"""Summarize the archived first failure stages by model and method."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--input", type=Path, default=root / "results/main_results.csv")
    args = parser.parse_args()
    counts = defaultdict(Counter)
    with args.input.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            counts[f"{row['model']}/{row['method']}"][row["first_failure_stage"]] += 1
    print(json.dumps(counts, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
