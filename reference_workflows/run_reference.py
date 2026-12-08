"""Generate independent reference outputs for tasks 01–50 from authorized inputs."""

import argparse
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "reproduction/reference"), str(ROOT / "scripts")]
GROUPS = [
    (1, 12, "region_reference"),
    (13, 16, "reference_patch_tasks"),
    (17, 20, "reference_line_tasks"),
    (21, 26, "reference_vector_tasks"),
    (27, 32, "reference_raster_tasks"),
    (33, 40, "region_reference"),
    (41, 50, "reference_textbook_tasks"),
]


def run_reference(task, bundle, destination):
    contract = json.loads((bundle / "public" / task / "output_contract.json").read_text(encoding="utf-8"))
    public = bundle / "public" / task
    catalog = json.loads((public / "catalog.json").read_text(encoding="utf-8"))
    inputs = {resource["id"]: public / resource["path"] for resource in catalog["resources"]}
    missing = [str(p) for p in inputs.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing inputs for task {task}: {', '.join(missing)}")
    module = next(name for first,last,name in GROUPS if first <= int(task) <= last)
    workflow = importlib.import_module(module).reference
    if module == "region_reference":
        return workflow(task, inputs, destination)
    destination.mkdir(parents=True, exist_ok=False)
    if module == "reference_textbook_tasks":
        suffix = {"Vector": ".gpkg", "Raster": ".tif"}[contract["type"]]
        target = destination / ("result" + suffix)
        workflow(task, inputs, target)
    elif contract["type"] == "Raster":
        import rasterio

        array, transform, crs, bands = workflow(task, inputs)
        target = destination / "result.tif"
        with rasterio.open(
            target, "w", driver="GTiff", width=array.shape[2], height=array.shape[1],
            count=array.shape[0], dtype=array.dtype, crs=crs, transform=transform, nodata=float("nan"),
        ) as dataset:
            dataset.write(array)
            dataset.descriptions = tuple(bands)
    else:
        target = destination / "result.gpkg"
        workflow(task, inputs).to_file(target, driver="GPKG", layer="result", index=False)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tasks", nargs="+", choices=[f"{i:02d}" for i in range(1,51)])
    args = parser.parse_args()
    for task in (args.tasks or [f"{i:02d}" for i in range(1,51)]):
        print(f"{task}: {run_reference(task, args.bundle, args.output / task)}", flush=True)


if __name__ == "__main__":
    main()
