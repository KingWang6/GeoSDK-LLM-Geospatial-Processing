"""Recalculate paper Tables 4–6 from archived results without GIS or API access."""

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


def bootstrap_interval(by_task, samples, size):
    estimates = sorted(sum(by_task[i] for i in draw) / size for draw in samples)
    return quantile(estimates, 0.025), quantile(estimates, 0.975)


def holm_adjust(p_values):
    """Return adjusted p-values in the original test order."""
    adjusted = [0.0] * len(p_values)
    previous = 0.0
    for rank, index in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        previous = min(1.0, max(previous, (len(p_values) - rank) * p_values[index]))
        adjusted[index] = previous
    return adjusted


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
    accuracy = []
    size = len(tasks) * len(MODELS)
    for method in METHODS:
        by_task = [sum(scores[task, model, method] for model in MODELS) for task in tasks]
        correct = sum(by_task)
        low, high = bootstrap_interval(by_task, samples, size)
        accuracy.append({
            "method": method, "n_episodes": size, "correct": correct, "accuracy": correct / size,
            "task_bootstrap_95_ci_low": low, "task_bootstrap_95_ci_high": high,
            "bootstrap_resamples": DRAWS, "bootstrap_seed": SEED,
        })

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
            low, high = bootstrap_interval(by_task, samples, size)
            stats.append({
                "model": group, "baseline": before, "comparison": after, "n_pairs": size,
                "both_correct": counts[1, 1], "both_incorrect": counts[0, 0],
                "gain": gains, "loss": losses, "discordant": discordant,
                "baseline_correct": counts[1, 1] + losses, "comparison_correct": counts[1, 1] + gains,
                "accuracy_difference": (gains - losses) / size,
                "mcnemar_exact_p_unadjusted": p,
                "task_bootstrap_95_ci_low": low,
                "task_bootstrap_95_ci_high": high,
                "bootstrap_resamples": DRAWS, "bootstrap_seed": SEED,
                "mcnemar_exact_p_holm": None,
            })
    # Table 6 corrects the model-specific tests as one family of nine.
    model_tests = [row for row in stats if row["model"] in MODELS]
    adjusted = holm_adjust([row["mcnemar_exact_p_unadjusted"] for row in model_tests])
    for row, p in zip(model_tests, adjusted, strict=True):
        row["mcnemar_exact_p_holm"] = p
    return pairs, stats, accuracy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--input", type=Path, default=root / "results/main_results.csv")
    parser.add_argument("--output", type=Path, default=Path("recomputed_statistics"))
    args = parser.parse_args()
    with args.input.open(encoding="utf-8-sig", newline="") as handle:
        pairs, stats, accuracy = calculate(list(csv.DictReader(handle)))
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "paired_comparisons.csv", pairs)
    write_csv(args.output / "statistical_results.csv", stats)
    write_csv(args.output / "method_accuracy.csv", accuracy)


if __name__ == "__main__":
    main()
