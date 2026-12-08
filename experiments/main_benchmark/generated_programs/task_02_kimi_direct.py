import os
import numpy as np
import pandas as pd
import geopandas as gpd
import pyogrio
from shapely import STRtree

TARGET_CRS = "EPSG:32650"
SEARCH_DISTANCE = 500.0
TIE_TOL = 1e-6


def read_first_layer(path):
    layers = pyogrio.list_layers(path)
    layer_name = layers[0][0]
    return gpd.read_file(path, layer=layer_name, engine="pyogrio")


def main():
    os.makedirs("outputs", exist_ok=True)

    metro = read_first_layer("inputs/resource_000.gpkg")
    bus = read_first_layer("inputs/resource_001.gpkg")

    # source_id is the original zero-based row index
    metro["source_id"] = np.arange(len(metro), dtype=int)

    if "source_id" not in bus.columns:
        bus["source_id"] = np.arange(len(bus), dtype=int)
    if "xy_id" not in bus.columns:
        # fallback: exact pre-projection coordinate pair identifier
        bus["xy_id"] = bus.geometry.apply(lambda g: f"{g.x},{g.y}")

    metro_utm = metro.to_crs(TARGET_CRS).reset_index(drop=True)
    bus_utm = bus.to_crs(TARGET_CRS).reset_index(drop=True)

    bus_geoms = bus_utm.geometry.values
    bus_src = bus_utm["source_id"].to_numpy()
    bus_xy = bus_utm["xy_id"].to_numpy()
    n_bus = len(bus_utm)

    tree = STRtree(bus_geoms)

    records = []
    unique_xy_counts = []
    nearest_ids = []
    nearest_ms = []

    for pt in metro_utm.geometry.values:
        if n_bus == 0:
            records.append(0)
            unique_xy_counts.append(0)
            nearest_ids.append(np.nan)
            nearest_ms.append(np.nan)
            continue

        within_idx = tree.query(pt.buffer(SEARCH_DISTANCE))
        rec = int(within_idx.size)
        uniq = int(len(set(bus_xy[within_idx]))) if rec > 0 else 0

        nearest_idx_arr = tree.query(pt, predicate="nearest")
        if nearest_idx_arr.size == 0:
            nid = np.nan
            ndist = np.nan
        else:
            nearest_idx = int(nearest_idx_arr[0])
            d_min = pt.distance(bus_geoms[nearest_idx])

            # resolve ties at the minimum distance by smallest source_id
            cand_idx = tree.query(pt.buffer(d_min + TIE_TOL))
            cand_dists = np.array(
                [pt.distance(bus_geoms[i]) for i in cand_idx], dtype=float
            )
            min_d = float(cand_dists.min())
            tie_mask = np.abs(cand_dists - min_d) <= TIE_TOL
            tie_idx = cand_idx[tie_mask]
            nid = int(bus_src[tie_idx].min())
            ndist = min_d

        records.append(rec)
        unique_xy_counts.append(uniq)
        nearest_ids.append(nid)
        nearest_ms.append(ndist)

    result = gpd.GeoDataFrame(
        {
            "source_id": metro_utm["source_id"].to_numpy(dtype=int),
            "bus500_records": np.array(records, dtype=int),
            "bus500_unique_xy": np.array(unique_xy_counts, dtype=int),
            "nearest_bus_id": np.array(nearest_ids, dtype=float),
            "nearest_bus_m": np.array(nearest_ms, dtype=float),
        },
        geometry=metro_utm.geometry.values,
        crs=TARGET_CRS,
    )

    if result["nearest_bus_id"].notna().all():
        result["nearest_bus_id"] = result["nearest_bus_id"].astype(int)

    result.to_file("outputs/result.gpkg", driver="GPKG", engine="pyogrio")


if __name__ == "__main__":
    main()