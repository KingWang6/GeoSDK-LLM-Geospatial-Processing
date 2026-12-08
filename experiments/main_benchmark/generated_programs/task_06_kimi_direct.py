import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString

INPUT_PATH = "inputs/resource_000.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    gdf = gpd.read_file(INPUT_PATH, engine="pyogrio")
    if "source_id" not in gdf.columns:
        gdf["source_id"] = np.arange(len(gdf), dtype=int)

    gdf["source_id"] = gdf["source_id"].astype(int)
    gdf = gdf.to_crs(TARGET_CRS)

    ids = gdf["source_id"].values
    coords = np.column_stack((gdf.geometry.x.values, gdf.geometry.y.values)).astype(np.float64)

    diff = coords[:, np.newaxis, :] - coords[np.newaxis, :, :]
    dists = np.sqrt(np.sum(diff ** 2, axis=2))
    np.fill_diagonal(dists, np.inf)

    records = []
    n = len(gdf)
    for i in range(n):
        order = np.lexsort((ids, dists[i]))
        rank = 0
        for j in order:
            if j == i:
                continue
            rank += 1
            if rank > 3:
                break
            records.append({
                "from_id": int(ids[i]),
                "to_id": int(ids[j]),
                "rank": rank,
                "distance_m": float(dists[i, j]),
                "geometry": LineString([coords[i], coords[j]]),
            })

    if records:
        out_gdf = gpd.GeoDataFrame(records, crs=TARGET_CRS)
    else:
        out_gdf = gpd.GeoDataFrame(
            columns=["from_id", "to_id", "rank", "distance_m", "geometry"],
            crs=TARGET_CRS,
        )
        out_gdf = out_gdf.set_geometry("geometry")

    out_gdf = out_gdf[["from_id", "to_id", "rank", "distance_m", "geometry"]]
    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", index=False)

if __name__ == "__main__":
    main()