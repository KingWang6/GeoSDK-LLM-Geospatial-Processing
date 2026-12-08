import json
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

from functional_gis_baseline.functions import functional_api_description
from geosdk.extended_operations import execute_extended
from geosdk.language import compile_source
from geosdk.registry import capabilities

ROOT = Path(__file__).resolve().parents[1]
OPERATOR = "geo:table.select:v1"


def table_select_spec(entries):
    return next(entry for entry in entries if entry["id"] == OPERATOR)


def test_table_select_public_contracts():
    contract = table_select_spec(capabilities())
    schema = json.loads((ROOT / "schemas/operations-v1.json").read_text(encoding="utf-8"))
    assert table_select_spec(schema) == contract

    for method in ("geosdk", "eager_python"):
        registry = ROOT / "operations" / method / "operation_registry.json"
        entry = table_select_spec(json.loads(registry.read_text(encoding="utf-8")))
        assert entry["parameters"] == contract["parameters"]
        assert entry["description"] == contract["summary"]
        assert entry["inputs"] == contract["inputs"] == {"collection": "Table"}
        assert entry["output"] == contract["output"] == "Table"
        if method == "geosdk":
            assert entry["function"] == "table.select_properties"
            assert entry["signature"] == "table.select_properties(*names)"
        else:
            eager = next(
                fn for fn in functional_api_description()["functions"]
                if fn["function"] == "table_select"
            )
            assert entry["signature"] == eager["signature"]


def test_table_select_compiles_and_preserves_row_and_requested_column_order():
    graph = compile_source(
        'img = geo.raster("image")\n'
        'table = img.statistics("B1", ["count", "mean"])\n'
        'result = table.select_properties("stat_mean", "stat_count")'
    )
    node = graph.nodes[-1]
    assert node.operator == OPERATOR
    assert node.output_type == "Table"
    assert node.params == {"by": ["stat_mean", "stat_count"]}

    data = pd.DataFrame({"stat_count": [2, 5], "stat_mean": [1.5, 3.0]}, index=[7, 2])
    selected = execute_extended("table.select", {"collection": data}, node.params)
    assert_frame_equal(selected, data[["stat_mean", "stat_count"]])
