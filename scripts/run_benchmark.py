"""Plan or run a new three-method benchmark with the packaged implementations."""

import argparse
import json
import os
import sys
from pathlib import Path

from geosdk_experiments.runner import ExperimentConfig, create_plan, run_plan

ROOT = Path(__file__).resolve().parents[1]
ARMS = {"direct": "python", "eager": "eager", "geosdk": "sdk"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("qwen", "deepseek", "kimi"))
    parser.add_argument("--bundle", type=Path, required=True, help="Authorized complete frozen bundle.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--methods", choices=ARMS, nargs="+", default=list(ARMS))
    parser.add_argument("--base-url", help="Qwen deployment URL, or override the API endpoint.")
    parser.add_argument("--execute", action="store_true", help="Call the model and execute generated programs locally.")
    args = parser.parse_args()
    models = json.loads((ROOT / "configs/models.yaml").read_text(encoding="utf-8"))
    settings = models[args.model]
    default_url = os.getenv("GEOSDK_BASE_URL") if args.model == "qwen" else "https://api.siliconflow.cn/v1"
    endpoint = args.base_url or default_url
    if not endpoint:
        parser.error("Supply --base-url or GEOSDK_BASE_URL for Qwen.")
    request = {k: v for k, v in settings["request"].items() if k not in {"temperature", "stream"}}
    config = ExperimentConfig(
        **request, base_url=endpoint, key_env=settings["api_key_env"],
        repetitions=1, max_repairs=0, execution_backend="local", python_executable=sys.executable,
        model_timeout_s=1800, execution_timeout_s=180, order_seed=20261105,
        arms=[ARMS[method] for method in dict.fromkeys(args.methods)],
    )
    if args.execute and not os.getenv(config.key_env):
        parser.error(f"Set {config.key_env} in the environment before execution.")
    print(json.dumps(create_plan(args.bundle, args.output, config), ensure_ascii=False, indent=2))
    if args.execute:
        print(json.dumps(run_plan(args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
