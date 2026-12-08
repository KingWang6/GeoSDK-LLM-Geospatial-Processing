"""Compare a produced artifact with an independent reference or reevaluate a frozen run."""

import argparse
import json
from pathlib import Path

from geosdk_experiments.benchmark_evaluation import compare_artifact
from reevaluate_formal_fixed_precision import compare_corrected, reevaluate

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    artifact = commands.add_parser("artifact", help="Compare two artifacts under a task contract.")
    artifact.add_argument("task", choices=[f"{i:02d}" for i in range(1,51)])
    artifact.add_argument("actual", type=Path)
    artifact.add_argument("reference", type=Path)
    run = commands.add_parser("run", help="Apply the fixed-precision policy to all delivered results in a run.")
    run.add_argument("plan", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--bundle", type=Path)
    args = parser.parse_args()
    if args.command == "artifact":
        contract_file = ROOT / f"benchmark/output_contracts/task_{args.task}.json"
        contract = json.loads(contract_file.read_text(encoding="utf-8"))
        print(json.dumps({"raw": compare_artifact(args.actual, args.reference, contract),
                          "fixed_precision": compare_corrected(args.actual, args.reference, contract)}, indent=2))
    else:
        policy = ROOT / "reproduction/protocol/geometry_reevaluation_policy_v2.json"
        result = reevaluate(args.plan, policy, args.output, bundle_path=args.bundle)
        print(json.dumps({"episodes": result["episodes"], "arms": result["arms"]}, indent=2))


if __name__ == "__main__":
    main()
