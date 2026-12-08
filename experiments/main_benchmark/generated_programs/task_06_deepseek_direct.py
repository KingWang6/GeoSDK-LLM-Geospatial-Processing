import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString

INPUT_PATH = "inputs/resource_000.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"


def main():
    gdf = gpd.read_file(INPUT_PATH)

    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")

    gdf = gdf.to_crs("EPSG:32650")
    gdf = gdf.reset_index(drop=True)

    if "source_id" not in gdf.columns:
        raise ValueError("Required field 'source_id' is missing from input.")

    source_ids = gdf["source_id"].astype("int64").to_numpy()
    xs = gdf.geometry.x.to_numpy(dtype=float)
    ys = gdf.geometry.y.to_numpy(dtype=float)

    n = len(gdf)
    all_indices = np.arange(n)
    valid = np.isfinite(xs) & np.isfinite(ys)

    records = []

    for i in range(n):
        if not valid[i]:
            continue

        dx = xs - xs[i]
        dy = ys - ys[i]
        distances = np.sqrt(dx * dx + dy * dy)

        candidates = all_indices[(all_indices != i) & valid]
        if candidates.size == 0:
            continue

        candidate_distances = distances[candidates]
        candidate_ids = source_ids[candidates]

        # Primary sort: distance ascending.
        # Secondary sort: neighbor source_id ascending.
        order = np.lexsort((candidate_ids, candidate_distances))

        k = min(3, candidates.size)
        for rank_index in range(k):
            j = candidates[order[rank_index]]

            records.append(
                {
                    "from_id": int(source_ids[i]),
                    "to_id": int(source_ids[j]),
                    "rank": int(rank_index + 1),
                    "distance_m": float(distances[j]),
                    "geometry": LineString([(xs[i], ys[i]), (xs[j], ys[j])]),
                }
            )

    if records:
        result = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:32650")
        result = result[["from_id", "to_id", "rank", "distance_m", "geometry"]]
    else:
        result = gpd.GeoDataFrame(
            {
                "from_id": pd.Series(dtype="int64"),
                "to_id": pd.Series(dtype="int64"),
                "rank": pd.Series(dtype="int64"),
                "distance_m": pd.Series(dtype="float64"),
            },
            geometry=[],
            crs="EPSG:32650",
        )

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    result.to_file(
        OUTPUT_PATH,
        layer="nearest_neighbors",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()