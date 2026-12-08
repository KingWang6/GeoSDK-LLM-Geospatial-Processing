"""Run and verify the six recorded mechanism configurations without model calls."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "experiments/mechanism_experiments"
sys.path.insert(0, str(EXPERIMENT))
from original_probe import compare_corrected, run_eager, run_sdk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    recorded = json.loads((EXPERIMENT / "execution_log.json").read_text(encoding="utf-8"))
    rows = []
    with TemporaryDirectory(prefix="geosdk-mechanism-") as folder:
        for pair in recorded["pairs"]:
            task, case = pair["task_id"], pair["case"]
            task_folder = args.bundle / "public" / task
            programs = EXPERIMENT / f"task_{task}" / case
            destination = Path(folder) / task / case
            contract = json.loads((task_folder / "output_contract.json").read_text(encoding="utf-8"))
            catalog = task_folder / "catalog.json"
            reference = args.bundle / "private" / task / "result.gpkg"
            row = {"task_id": task, "case": case}
            for label, name, run, output in (
                ("sdk", "geosdk.py", run_sdk, destination / "sdk"),
                ("eager", "eager_python.py", run_eager, destination / "eager" / "result.gpkg"),
            ):
                report, artifact = run((programs / name).read_text(encoding="utf-8"), catalog, output)
                report["actual_kernel_calls"] = len(report["completed_operations"])
                report["reference_passed"] = (
                    compare_corrected(artifact, reference, contract)["passed"] if artifact is not None else None
                )
                for field in ("actual_kernel_calls", "completed_operations", "phase", "reference_passed"):
                    if report[field] != pair[label][field]:
                        raise ValueError(f"{task}/{case}/{label}: changed {field}: {report[field]}")
                error = report.get("error", {}).get("code")
                if error != pair[label].get("error", {}).get("code"):
                    raise ValueError(f"{task}/{case}/{label}: changed error code: {error}")
                row[label] = report
            rows.append(row)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({"model_requests": 0, "pairs": rows}, handle, indent=2)
        handle.write("\n")
    print(f"Verified {len(rows)} configurations across two methods.")


if __name__ == "__main__":
    main()
