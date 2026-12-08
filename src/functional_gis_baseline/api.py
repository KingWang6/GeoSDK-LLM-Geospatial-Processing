"""Function-oriented, immediate-execution GIS API for the Python baseline.

The API exposes ordinary functions over materialized RasterValue, GeoDataFrame and
DataFrame objects, using the baseline's own operation contracts and GIS kernels.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pydantic import ValidationError

from .catalog import file_sha256
from .contracts import OPERATIONS_BY_NAME
from .errors import BaselineError
from .functions import function_name, function_signature
from .kernels import describe_raster, describe_vector, execute
from .values import RasterValue

_OUTPUT_SUFFIX = {"Raster": ".tif", "Vector": ".gpkg", "Table": ".json"}


def _value_type(value):
    if isinstance(value, RasterValue):
        return "Raster"
    if isinstance(value, gpd.GeoDataFrame):
        return "Vector"
    if isinstance(value, pd.DataFrame):
        return "Table"
    return None


def _validate_operation_parameters(operation, inputs, params):
    if operation in {
        "raster.add",
        "raster.subtract",
        "raster.multiply",
        "raster.divide",
        "raster.compare",
    } and ("other" in inputs) == (params["scalar"] is not None):
        raise BaselineError(
            "PARAMETER", "Provide exactly one other raster or scalar", operation=operation
        )
    if "names" in params:
        names = params["names"]
        if any(not name.strip() for name in names) or len(names) != len(set(names)):
            raise BaselineError(
                "PARAMETER", "Names must be nonempty and unique", operation=operation
            )
    if "statistics" in params and len(params["statistics"]) != len(set(params["statistics"])):
        raise BaselineError("PARAMETER", "Statistics must be unique", operation=operation)


class FunctionalGIS:
    """Provides ordinary function-style GIS operations over materialized data.

    Example:
        image = read_raster("D1")
        zones = read_vector("D2")
        selected = select_bands(image, names=["B8", "B4"])
        ndvi = normalized_difference(selected, "B8", "B4", name="NDVI")
        result = zonal_statistics(ndvi, zones, band="NDVI",
                                  statistics=["count", "mean"])

    Functions are exposed through namespace() and injected into the generated
    program's global namespace by the trusted experiment worker.
    """

    def __init__(self, catalog, max_cells: int = 10_000_000, max_operations: int = 512):
        self.catalog = catalog
        self._max_cells = max_cells
        self._max_operations = max_operations
        self._operation_count = 0
        self._trace: list[dict[str, Any]] = []
        self._started = time.perf_counter()
        function_names = [function_name(name) for name in OPERATIONS_BY_NAME]
        if len(function_names) != len(set(function_names)):
            raise RuntimeError("Operation aliases must map to unique Python function names.")
        self._functions = {
            function_name(name): self._make_function(name, spec)
            for name, spec in OPERATIONS_BY_NAME.items()
        }
        self._functions["normalized_difference"] = self.normalized_difference
        self._functions["outputs"] = self.outputs

    def _make_function(self, operation_name, spec):
        public_name = function_name(operation_name)
        signature = function_signature(spec, operation_name)
        input_names = list(spec.inputs)
        parameter_names = list(spec.params.model_fields)

        def operation_function(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            arguments = bound.arguments
            inputs = {
                name: arguments[name] for name in input_names if arguments.get(name) is not None
            }
            params = {name: arguments[name] for name in parameter_names}
            return self._apply(operation_name, inputs, params)

        operation_function.__name__ = public_name
        operation_function.__qualname__ = public_name
        operation_function.__signature__ = signature
        operation_function.__doc__ = (
            f"{spec.summary}\nInputs: {spec.inputs}. Optional inputs: {list(spec.optional_inputs)}."
        )
        return operation_function

    def namespace(self):
        """Return the bare function names available to a generated Python script."""
        return dict(self._functions)

    def _apply(self, operation_name, inputs, params):
        spec = OPERATIONS_BY_NAME[operation_name]
        required = set(spec.inputs) - set(spec.optional_inputs)
        supplied = set(inputs)
        if not required <= supplied or supplied - set(spec.inputs):
            raise BaselineError(
                "INPUT_SLOTS",
                "Unexpected or missing operation inputs",
                operation=operation_name,
                required=sorted(required),
                supplied=sorted(supplied),
            )

        for key, value in inputs.items():
            expected = spec.inputs[key]
            actual = _value_type(value)
            if actual != expected:
                raise BaselineError(
                    "INPUT_TYPE",
                    "Input has the wrong data type",
                    operation=operation_name,
                    input=key,
                    expected=expected,
                    actual=actual,
                )

        try:
            normalized = spec.params.model_validate(params).model_dump(mode="json")
        except ValidationError as exc:
            raise BaselineError(
                "PARAMETER",
                "Invalid operation parameters",
                operation=operation_name,
                errors=exc.errors(include_url=False, include_input=False, include_context=False),
            ) from exc

        _validate_operation_parameters(operation_name, inputs, normalized)

        if self._operation_count >= self._max_operations:
            raise BaselineError(
                "OPERATION_LIMIT",
                "A functional Python program may contain at most the configured number of GIS operations",
                max_operations=self._max_operations,
            )

        self._operation_count += 1
        operation_id = f"e{self._operation_count}"
        started = time.perf_counter()
        try:
            value = execute(operation_name, inputs, normalized, self.catalog, self._max_cells)
            if isinstance(value, RasterValue) and value.data.size > self._max_cells:
                raise BaselineError(
                    "CELL_LIMIT",
                    "Intermediate raster exceeds this prototype's cell limit",
                    max_cells=self._max_cells,
                )
        except BaselineError as exc:
            exc.details.setdefault("operation_id", operation_id)
            exc.details.setdefault("operation", operation_name)
            raise
        except Exception as exc:
            raise BaselineError(
                "EXECUTION",
                "GIS operation failed during immediate execution",
                operation_id=operation_id,
                operation=operation_name,
                reason=str(exc),
            ) from exc

        self._trace.append(
            {
                "operation_id": operation_id,
                "operation": operation_name,
                "elapsed_s": time.perf_counter() - started,
            }
        )
        return value

    def normalized_difference(
        self, image: RasterValue, positive_band: str, negative_band: str, name: str = "index"
    ):
        """Calculate (positive-negative)/(positive+negative) as immediate function calls."""
        select = self._functions["select_bands"]
        subtract = self._functions["subtract_rasters"]
        add = self._functions["add_rasters"]
        divide = self._functions["divide_rasters"]
        rename = self._functions["rename_bands"]
        positive = select(image, names=[positive_band])
        negative = select(image, names=[negative_band])
        numerator = subtract(positive, negative)
        denominator = add(positive, negative)
        return rename(divide(numerator, denominator), names=[name])

    @staticmethod
    def outputs(names, values):
        if (
            not names
            or len(names) != len(values)
            or len(set(names)) != len(names)
            or any(not isinstance(name, str) or not name.strip() for name in names)
        ):
            raise BaselineError(
                "OUTPUT", "Provide matching unique nonempty output names and values"
            )
        if any(_value_type(value) is None for value in values):
            raise BaselineError(
                "OUTPUT_TYPE", "Every output must be a Raster, Vector or Table value"
            )
        return dict(zip(names, values))

    @staticmethod
    def output_suffix(result):
        if isinstance(result, dict):
            return ".json"
        suffix = _OUTPUT_SUFFIX.get(_value_type(result))
        if suffix is None:
            raise BaselineError(
                "OUTPUT_TYPE",
                "Unsupported result object",
                actual_type=type(result).__name__,
            )
        return suffix

    @staticmethod
    def _write_artifact(value: Any, path: Path) -> dict[str, Any]:
        if isinstance(value, RasterValue):
            with rasterio.open(
                path,
                "w",
                driver="GTiff",
                width=value.data.shape[2],
                height=value.data.shape[1],
                count=value.data.shape[0],
                dtype="float64",
                crs=value.crs,
                transform=value.transform,
                nodata=float("nan"),
            ) as dataset:
                dataset.write(value.data.filled(np.nan))
                dataset.descriptions = tuple(value.bands)
            metadata = describe_raster(path)
            output_type = "Raster"
        elif isinstance(value, gpd.GeoDataFrame):
            value.to_file(
                path,
                layer="result",
                driver="GPKG",
                engine="pyogrio",
                index=False,
            )
            metadata = describe_vector(path)
            output_type = "Vector"
        elif isinstance(value, pd.DataFrame):
            records = json.loads(value.to_json(orient="records", double_precision=15))
            path.write_text(
                json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False),
                encoding="utf-8",
            )
            metadata = {"fields": list(value.columns), "rows": len(value)}
            output_type = "Table"
        else:
            raise BaselineError(
                "OUTPUT_TYPE",
                "Unsupported output value",
                actual_type=type(value).__name__,
            )

        return {
            "type": output_type,
            "path": path.name,
            "sha256": file_sha256(path),
            "metadata": metadata,
        }

    def write_result(self, result, output_path: str | Path):
        """Serialize one materialized result or a named output dictionary."""
        target = Path(output_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise BaselineError("OUTPUT_EXISTS", "Output target already exists", path=str(target))

        named_outputs = isinstance(result, dict)
        outputs = result if named_outputs else {"result": result}
        if not outputs:
            raise BaselineError("OUTPUT", "At least one output is required")
        for name, value in outputs.items():
            if not isinstance(name, str) or not name.strip() or _value_type(value) is None:
                raise BaselineError("OUTPUT", "Output names and materialized values must be valid")

        report_outputs = {}
        if named_outputs:
            if target.suffix.lower() != ".json":
                raise BaselineError(
                    "OUTPUT_TYPE",
                    "Named outputs require a JSON manifest target",
                    path=str(target),
                )
            manifest = {}
            for index, (name, value) in enumerate(outputs.items()):
                suffix = _OUTPUT_SUFFIX[_value_type(value)]
                artifact = target.parent / f"artifact_{index:02d}{suffix}"
                if artifact.exists():
                    raise BaselineError(
                        "OUTPUT_EXISTS",
                        "Named output artifact already exists",
                        path=str(artifact),
                    )
                report_outputs[name] = self._write_artifact(value, artifact)
                manifest[name] = artifact.name
            target.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        else:
            name, value = next(iter(outputs.items()))
            expected_suffix = _OUTPUT_SUFFIX[_value_type(value)]
            if target.suffix.lower() != expected_suffix:
                raise BaselineError(
                    "OUTPUT_TYPE",
                    "Output path suffix does not match the result data type",
                    expected_suffix=expected_suffix,
                    actual_suffix=target.suffix.lower(),
                )
            report_outputs[name] = self._write_artifact(value, target)

        return {
            "execution_mode": "functional_python",
            "catalog_sha256": self.catalog.snapshot(),
            "outputs": report_outputs,
            "trace": list(self._trace),
            "validation_scope": "per_operation_input_and_parameter_contracts",
            "elapsed_s": time.perf_counter() - self._started,
        }
