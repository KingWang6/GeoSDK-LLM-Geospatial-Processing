"""Run matched local probes of early rejection and unused-branch pruning."""

import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from functional_gis_baseline import api as functional
from functional_gis_baseline.catalog import Catalog as FunctionalCatalog
from functional_gis_baseline.errors import BaselineError
from functional_gis_baseline.functions import function_name
from geosdk.catalog import Catalog
from geosdk.errors import GeoError
from geosdk.language import compile_source
from geosdk.models import Graph
from geosdk.runtime import Executor
from reevaluate_formal_fixed_precision import compare_corrected

BUNDLE = ROOT / "opensource/bundle"
ARTIFACTS = ROOT / "outputs/experiment50-records/artifacts"

LATE_TYPE_ERROR = {
    "sdk": "result = geo.zonal_statistics(result, result, band='Elevation', statistics=['mean'])",
    "eager": "result = zonal_statistics(result, result, band='Elevation', statistics=['mean'])",
}
UNUSED_BRANCH = {
    "sdk": "unused_buffer = result.buffer(1.0)\nunused = unused_buffer.measure('probe_area', 'area')",
    "eager": "unused_buffer = buffer_vector(result, distance=1.0)\n"
    "unused = vector_measure(unused_buffer, field='probe_area', metric='area')",
}


class CountingExecutor(Executor):
    def __init__(self, catalog):
        super().__init__(catalog)
        self.completed = []

    def _operation(self, node, inputs):
        value = super()._operation(node, inputs)
        self.completed.append(node.operator.split(":")[1])
        return value


def functional_source(graph):
    variables = {node.id: f"v{i}" for i, node in enumerate(graph.nodes)}
    lines = []
    for node in graph.nodes:
        name = function_name(node.operator.split(":")[1])
        args = [f"{key}={variables[ref.ref]}" for key, ref in node.inputs.items()]
        args.extend(f"{key}={value!r}" for key, value in node.params.items())
        lines.append(f"{variables[node.id]} = {name}({', '.join(args)})")
    lines.append(f"result = {variables[graph.outputs['result'].ref]}")
    return "\n".join(lines) + "\n"


def run_sdk(source, catalog_path, directory):
    executor = CountingExecutor(Catalog.from_file(catalog_path))
    state = {"completed_operations": executor.completed, "phase": "source_compilation"}
    try:
        graph = compile_source(source)
        state["graph_nodes"] = len(graph.nodes)
        state["phase"] = "graph_validation_and_execution"
        output = executor.execute(graph, directory)
        state["phase"] = "delivered"
        return state, directory / output["outputs"]["result"]["path"]
    except GeoError as error:
        state["error"] = error.as_dict()
        return state, None


def run_eager(source, catalog_path, output):
    gis = functional.FunctionalGIS(FunctionalCatalog.from_file(catalog_path))
    namespace = {**gis.namespace(), "__builtins__": {}}
    completed = []
    execute = functional.execute
    state = {"phase": "function_execution", "completed_operations": completed}

    def track(name, *args):
        value = execute(name, *args)
        completed.append(name)
        return value

    try:
        with patch.object(functional, "execute", track):
            exec(compile(source, "<mechanism probe>", "exec"), namespace)
        gis.write_result(namespace["result"], output)
        state["phase"] = "delivered"
        return state, output
    except BaselineError as error:
        state["error"] = error.as_dict()
        return state, None


def broken_graph_probe(graph, catalog_path, output):
    payload = graph.model_dump(mode="json")
    node = payload["nodes"][-1]
    slot = next(iter(node["inputs"]))
    node["inputs"][slot]["ref"] = "missing-probe-node"
    executor = CountingExecutor(Catalog.from_file(catalog_path))
    try:
        executor.execute(Graph.model_validate(payload), output)
    except GeoError as error:
        assert error.code == "NODE_REFERENCE" and not executor.completed
        return {
            "task_id": "39",
            "phase": "graph_validation",
            "completed_operations": 0,
            "error": error.as_dict(),
        }
    raise AssertionError("Malformed graph was accepted")


def main():
    pairs = []
    cases = {
        "control": {"sdk": "", "eager": ""},
        "late_type_error": LATE_TYPE_ERROR,
        "unused_branch": UNUSED_BRANCH,
    }
    for task in ("26", "39"):
        public = BUNDLE / "public" / task
        contract = json.loads((public / "output_contract.json").read_text(encoding="utf-8"))
        catalog = public / "catalog.json"
        reference = BUNDLE / "private" / task / "result.gpkg"
        sdk = (ARTIFACTS / task / "deepseek/sdk/program.py").read_text(encoding="utf-8")
        base_graph = compile_source(sdk)
        eager = functional_source(base_graph)
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            output = Path(folder)
            by_case = {}
            for case, extra in cases.items():
                sdk_run, sdk_file = run_sdk(sdk + "\n" + extra["sdk"], catalog, output / case / "sdk")
                eager_run, eager_file = run_eager(
                    eager + "\n" + extra["eager"], catalog, output / case / "eager/result.gpkg"
                )
                for outcome, artifact in ((sdk_run, sdk_file), (eager_run, eager_file)):
                    outcome["actual_kernel_calls"] = len(outcome["completed_operations"])
                    outcome["reference_passed"] = (
                        compare_corrected(artifact, reference, contract)["passed"] if artifact else None
                    )
                pair = {"task_id": task, "case": case, "sdk": sdk_run, "eager": eager_run}
                pairs.append(pair)
                by_case[case] = pair
                print(json.dumps({
                    "task": task, "case": case,
                    "sdk": {key: value for key, value in sdk_run.items() if key != "completed_operations"},
                    "eager": {key: value for key, value in eager_run.items() if key != "completed_operations"},
                }), flush=True)

            control = by_case["control"]
            fault = by_case["late_type_error"]
            unused = by_case["unused_branch"]
            assert control["sdk"]["reference_passed"] and control["eager"]["reference_passed"]
            assert Counter(control["sdk"]["completed_operations"]) == Counter(control["eager"]["completed_operations"])
            assert fault["sdk"]["error"]["code"] == fault["eager"]["error"]["code"] == "INPUT_TYPE"
            assert fault["sdk"]["phase"] == "source_compilation"
            assert fault["sdk"]["actual_kernel_calls"] == 0
            assert fault["eager"]["actual_kernel_calls"] == control["eager"]["actual_kernel_calls"]
            assert unused["sdk"]["reference_passed"] and unused["eager"]["reference_passed"]
            assert unused["sdk"]["actual_kernel_calls"] == control["sdk"]["actual_kernel_calls"]
            assert unused["eager"]["completed_operations"][-2:] == ["vector.buffer", "vector.measure"]
            assert unused["eager"]["actual_kernel_calls"] == control["eager"]["actual_kernel_calls"] + 2
            if task == "39":
                graph_only = broken_graph_probe(base_graph, catalog, output / "broken-graph")

    report = {
        "scope": "Two tasks, equivalent known working workflows, two controlled variants and one GeoSDK graph-only diagnostic. Kernel calls include resource loads.",
        "model_requests": 0,
        "pairs": pairs,
        "graph_only_diagnostic": graph_only,
    }
    output = Path(__file__).with_name("results.json")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
