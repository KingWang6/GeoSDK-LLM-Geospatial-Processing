"""Pair fixed-precision functional-baseline scores with the original two arms."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

MODELS = ("qwen", "deepseek", "kimi")
TASKS = tuple(f"{index:02d}" for index in range(1, 51))
ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read_scores(path, rows, key, value, expected_keys):
    scores = {}
    for row in rows:
        pair = key(row)
        if pair in scores or row[value] not in {"True", "False"}:
            raise ValueError(f"Duplicate or invalid score for {pair} in {path}")
        if row["infrastructure_error"] != "False":
            raise ValueError(f"Infrastructure failure for {pair} in {path}")
        scores[pair] = row[value] == "True"
    if scores.keys() != expected_keys:
        raise ValueError(f"Incomplete or unexpected model-task scores in {path}")
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--historical-episodes",
        type=Path,
        default=ROOT.parent / "outputs/experiment50-records/episodes.csv",
    )
    parser.add_argument("--scores-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prior = args.historical_episodes
    original = read_scores(
        prior,
        read_rows(prior),
        lambda r: (r["model"], r["task_number"], r["arm"]),
        "primary_correct",
        {(model, task, arm) for model in MODELS for task in TASKS for arm in ("python", "sdk")},
    )
    pairs = []
    for model in MODELS:
        path = args.scores_root / f"{model}-reeval-v1" / "episodes.csv"
        eager = read_scores(
            path,
            read_rows(path),
            lambda r: (r["task_id"], r["arm"], r["repetition"]),
            "reevaluated_correct",
            {(task, "eager", "1") for task in TASKS},
        )
        for task in TASKS:
            pairs.append(
                {
                    "model": model,
                    "task_id": task,
                    "python_correct": original[model, task, "python"],
                    "eager_correct": eager[task, "eager", "1"],
                    "sdk_correct": original[model, task, "sdk"],
                }
            )
    comparisons = []
    for label in (*MODELS, "all"):
        rows = [r for r in pairs if label == "all" or r["model"] == label]
        for before, after in (("python", "eager"), ("eager", "sdk")):
            counts = Counter((r[f"{before}_correct"], r[f"{after}_correct"]) for r in rows)
            comparisons.append(
                {
                    "model": label,
                    "before": before,
                    "after": after,
                    "tasks": len(rows),
                    "before_correct": counts[True, False] + counts[True, True],
                    "after_correct": counts[False, True] + counts[True, True],
                    "before_only": counts[True, False],
                    "after_only": counts[False, True],
                    "both_correct": counts[True, True],
                    "both_wrong": counts[False, False],
                }
            )
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "pairs.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(pairs[0]))
        writer.writeheader()
        writer.writerows(pairs)
    (args.output / "summary.json").write_text(
        json.dumps({"paired_model_task_units": len(pairs), "comparisons": comparisons}, indent=2)
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
