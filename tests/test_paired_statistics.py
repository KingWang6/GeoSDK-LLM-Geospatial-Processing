import csv
import runpy
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/paired_statistics.py"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_holm_adjustment_preserves_order_and_monotonicity():
    holm_adjust = runpy.run_path(str(SCRIPT))["holm_adjust"]
    assert holm_adjust([0.72, 0.03, 0.01, 0.035, 0.60]) == [1.0, 0.12, 0.05, 0.12, 1.0]


def test_paper_statistics_cli_reproduces_published_csvs(tmp_path):
    subprocess.run(
        [sys.executable, str(SCRIPT), "--output", str(tmp_path)],
        check=True,
    )
    for filename in ("method_accuracy.csv", "paired_comparisons.csv", "statistical_results.csv"):
        assert read_csv(tmp_path / filename) == read_csv(ROOT / "results" / filename)

    stats = read_csv(tmp_path / "statistical_results.csv")
    pooled = [row for row in stats if row["model"] == "all"]
    model_specific = [row for row in stats if row["model"] != "all"]
    assert len(pooled) == 3 and all(not row["mcnemar_exact_p_holm"] for row in pooled)
    assert len(model_specific) == 9 and all(row["mcnemar_exact_p_holm"] for row in model_specific)
