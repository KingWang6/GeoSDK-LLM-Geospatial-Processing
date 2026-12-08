import os
import numpy as np
import geopandas as gpd
from shapely.strtree import STRtree

INPUT_PARCELS = "inputs/resource_000.gpkg"
INPUT_BLOCKS = "inputs/resource_001.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32616"


def ensure_crs(gdf, crs):
    if gdf.crs is None:
        return gdf.set_crs(crs)
    return gdf.to_crs(crs)


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    parcels = gpd.read_file(INPUT_PARCELS, engine="pyogrio")
    blocks = gpd.read_file(INPUT_BLOCKS, engine="pyogrio")

    parcels = ensure_crs(parcels, TARGET_CRS)
    blocks = ensure_crs(blocks, TARGET_CRS)

    parcels = parcels[parcels["landuse"] == 0].copy()

    block_geoms = blocks.geometry.values
    block_ids = blocks["source_id"].to_numpy()

    tree = STRtree(block_geoms)

    nearest_ids = []
    nearest_dists = []

    for geom in parcels.geometry:
        idxs, dists = tree.query_nearest(
            geom, return_distance=True, all_matches=True
        )
        if np.ndim(idxs) == 0:
            idxs = np.array([idxs])
            dists = np.array([dists])

        cand_ids = block_ids[idxs]
        tie_idx = idxs[np.argmin(cand_ids)]

        nearest_ids.append(int(block_ids[tie_idx]))
        nearest_dists.append(float(dists[0]))

    out = gpd.GeoDataFrame(
        {
            "source_id": parcels["source_id"].values,
            "parcel_area_m2": parcels.geometry.area.values,
            "nearest_id": nearest_ids,
            "nearest_distance": nearest_dists,
        },
        geometry=parcels.geometry.values,
        crs=parcels.crs,
    )

    out = out[
        ["source_id", "parcel_area_m2", "nearest_id", "nearest_distance", "geometry"]
    ]

    out.to_file(OUTPUT_PATH, driver="GPKG", layer="result", index=False)


if __name__ == "__main__":
    main()