import os

import numpy as np
import pandas as pd
import geopandas as gpd

BLOCKS_PATH = "inputs/resource_000.gpkg"
PARCELS_PATH = "inputs/resource_001.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "result"


def ensure_epsg32616(gdf):
    if gdf.crs is None:
        return gdf.set_crs("EPSG:32616")
    try:
        epsg = gdf.crs.to_epsg()
    except Exception:
        epsg = None
    if epsg != 32616:
        return gdf.to_crs("EPSG:32616")
    return gdf


def main():
    blocks = gpd.read_file(BLOCKS_PATH, engine="pyogrio").reset_index(drop=True)
    parcels = gpd.read_file(PARCELS_PATH, engine="pyogrio").reset_index(drop=True)

    blocks = ensure_epsg32616(blocks)
    parcels = ensure_epsg32616(parcels)

    blocks["source_id"] = np.arange(1, len(blocks) + 1, dtype=np.int64)
    parcels["source_id"] = np.arange(1, len(parcels) + 1, dtype=np.int64)

    block_area = blocks.geometry.area.astype(float).to_numpy()

    if "landuse" in parcels.columns:
        try:
            landuse_numeric = pd.to_numeric(parcels["landuse"], errors="coerce")
        except Exception:
            landuse_numeric = pd.Series(np.nan, index=parcels.index)

        code1_mask = landuse_numeric == 1
        if not code1_mask.any():
            code1_mask = (
                parcels["landuse"]
                .astype(str)
                .str.strip()
                .isin({"1", "1.0", "01"})
            )
        code1 = parcels.loc[code1_mask].copy()
    else:
        code1 = parcels.iloc[0:0].copy()

    counts = np.zeros(len(blocks), dtype=np.int64)

    if len(blocks) > 0 and len(code1) > 0:
        block_pairs = blocks[["source_id", "geometry"]].copy()
        parcel_pairs = code1[["source_id", "geometry"]].rename(
            columns={"source_id": "parcel_source_id"}
        )

        joined = gpd.sjoin(
            block_pairs,
            parcel_pairs,
            how="inner",
            predicate="intersects",
        )

        if len(joined) > 0:
            counted = joined.groupby("source_id", sort=False)["parcel_source_id"].nunique()
            counts = (
                counted.reindex(blocks["source_id"].to_numpy(), fill_value=0)
                .to_numpy(dtype=np.int64)
            )

    result = gpd.GeoDataFrame(
        {
            "source_id": blocks["source_id"].to_numpy(dtype=np.int64),
            "block_area_m2": block_area,
            "code1_count": counts,
        },
        geometry=blocks.geometry.copy(),
        crs=blocks.crs,
    )

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    result.to_file(
        OUTPUT_PATH,
        layer=OUTPUT_LAYER,
        driver="GPKG",
        index=False,
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()