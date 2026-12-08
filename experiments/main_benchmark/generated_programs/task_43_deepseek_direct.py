import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyogrio

DISTRICTS_PATH = "inputs/resource_000.gpkg"
OFFICES_PATH = "inputs/resource_001.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "result"


def main():
    districts = gpd.read_file(DISTRICTS_PATH)
    offices = gpd.read_file(OFFICES_PATH)

    districts = districts.reset_index(drop=True)

    out = districts[["source_id", "geometry"]].copy()
    out["area_m2"] = out.geometry.area.astype(float)

    district_geoms = out[["geometry"]].copy()
    district_geoms["__district_index"] = np.arange(len(district_geoms), dtype=np.int64)

    joined = gpd.sjoin(
        district_geoms,
        offices[["geometry"]],
        how="inner",
        predicate="intersects",
    )

    counts = joined.groupby("__district_index").size()
    out["office_count"] = counts.reindex(out.index, fill_value=0).astype("int64")

    out = out[["source_id", "area_m2", "office_count", "geometry"]]

    output_path = Path(OUTPUT_PATH)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    pyogrio.write_dataframe(
        out,
        str(output_path),
        layer=OUTPUT_LAYER,
        driver="GPKG",
    )


if __name__ == "__main__":
    main()