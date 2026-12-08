"""Freeze the functional-baseline plan for each selected model without sending requests."""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "src"))


def main():
    from geosdk.catalog import file_sha256
    from geosdk_experiments.runner import ExperimentConfig, create_plan

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, default=ROOT / "bundle")
    parser.add_argument("--models", nargs="+", choices=["qwen", "deepseek", "kimi"])
    parser.add_argument("--qwen-url", default=os.getenv("GEOSDK_BASE_URL"))
    args = parser.parse_args()
    protocol = json.loads(
        (ROOT / "protocol/formal_protocol_50_v1.json").read_text(encoding="utf-8")
    )
    if file_sha256(args.bundle / "bundle.json") != protocol["task_data"]["bundle_json_sha256"]:
        parser.error("The bundle does not match the recorded 50-task manifest.")
    labels = set(args.models or ("qwen", "deepseek", "kimi"))
    if "qwen" in labels and not args.qwen_url:
        parser.error("Set GEOSDK_BASE_URL or pass --qwen-url to plan the local Qwen arm.")
    for model in protocol["models"]:
        label = model["label"]
        if label not in labels:
            continue
        config = ExperimentConfig(
            base_url=args.qwen_url if label == "qwen" else model["base_url"],
            model=model["model_id"],
            key_env=model["key_env"],
            max_tokens=model["max_tokens"],
            reasoning_effort=model["reasoning_effort"],
            enable_thinking=model["enable_thinking"],
            thinking_budget=model["thinking_budget"],
            max_repairs=protocol["request_policy"]["max_repairs"],
            arms=["eager"],
        )
        print(json.dumps({"model": label, **create_plan(args.bundle, args.output / label, config)}))


if __name__ == "__main__":
    main()
