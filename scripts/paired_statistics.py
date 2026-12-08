"""Recalculate the paired tables and task-cluster bootstrap without GIS or API access."""

import argparse
import csv
import math
import random
from collections import Counter
from pathlib import Path

MODELS = ("qwen", "deepseek", "kimi")
METHODS = ("direct", "eager", "geosdk")
COMPARISONS = (("direct", "eager"), ("eager", "geosdk"), ("direct", "geosdk"))
DRAWS = 20000
SEED = 20261208


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def quantile(values, fraction):
    position = (len(values) - 1) * fraction
    lower = math.floor(position)
    return values[lower] + (values[math.ceil(position)] - values[lower]) * (position - lower)


def calculate(records):
    scores = {
        (row["task_id"], row["model"], row["method"]): int(row["primary_correct"])
        for row in records
    }
    tasks = [f"{i:02d}" for i in range(1, 51)]
    expected = {(t, m, a) for t in tasks for m in MODELS for a in METHODS}
    if set(scores) != expected or len(records) != len(expected) or set(scores.values()) - {0, 1}:
        raise ValueError("Expected one binary result for each of 50 tasks × 3 models × 3 methods.")
    pairs = [
        {
            "task_id": task,
            "model": model,
            **{f"{method}_correct": scores[task, model, method] for method in METHODS},
            **{
                f"{after}_minus_{before}": scores[task, model, after] - scores[task, model, before]
                for before, after in COMPARISONS
            },
        }
        for task in tasks for model in MODELS
    ]
    rng = random.Random(SEED)
    samples = [rng.choices(range(len(tasks)), k=len(tasks)) for _ in range(DRAWS)]
    stats = []
    for group in ("all", *MODELS):
        models = MODELS if group == "all" else (group,)
        for before, after in COMPARISONS:
            values = [(scores[t, m, before], scores[t, m, after]) for t in tasks for m in models]
            counts = Counter(values)
            gains, losses = counts[0, 1], counts[1, 0]
            discordant = gains + losses
            p = min(1.0, 2 * sum(math.comb(discordant, i) for i in range(min(gains, losses)+1)) / 2**discordant)
            by_task = [sum(scores[t, m, after] - scores[t, m, before] for m in models) for t in tasks]
            size = len(values)
            boot = sorted(sum(by_task[i] for i in draw) / size for draw in samples)
            stats.append({
                "model": group, "baseline": before, "comparison": after, "n_pairs": size,
                "both_correct": counts[1, 1], "both_incorrect": counts[0, 0],
                "gain": gains, "loss": losses, "discordant": discordant,
                "baseline_correct": counts[1, 1] + losses, "comparison_correct": counts[1, 1] + gains,
                "accuracy_difference": (gains - losses) / size,
                "mcnemar_exact_p_unadjusted": p,
                "task_bootstrap_95_ci_low": quantile(boot, 0.025),
                "task_bootstrap_95_ci_high": quantile(boot, 0.975),
                "bootstrap_resamples": DRAWS, "bootstrap_seed": SEED,
            })
    return pairs, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--input", type=Path, default=root / "results/main_results.csv")
    parser.add_argument("--output", type=Path, default=Path("recomputed_statistics"))
    args = parser.parse_args()
    with args.input.open(encoding="utf-8-sig", newline="") as handle:
        pairs, stats = calculate(list(csv.DictReader(handle)))
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "paired_comparisons.csv", pairs)
    write_csv(args.output / "statistical_results.csv", stats)


if __name__ == "__main__":
    main()
