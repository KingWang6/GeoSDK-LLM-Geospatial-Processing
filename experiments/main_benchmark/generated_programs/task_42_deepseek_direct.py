#!/usr/bin/env python3

import os
import math

import numpy as np
import pandas as pd
import geopandas as gpd
import pyogrio
from pyproj import CRS

PARCELS_PATH = "inputs/resource_000.gpkg"
BLOCKS_PATH = "inputs/resource_001.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "result"

TARGET_CRS = CRS.from_epsg(32616)
TARGET_CRS_STRING = "EPSG:32616"


def read_first_layer(path):
    """Read the first vector layer from a GeoPackage."""
    layers = pyogrio.list_layers(path)
    if layers is None or len(layers) == 0:
        return gpd.read_file(path)
    layer_name = str(layers[0][0])
    return gpd.read_file(path, layer=layer_name)


def ensure_source_id(gdf):
    """Use source_id when present, otherwise assign a stable 1-based row id."""
    gdf = gdf.copy()
    if "source_id" not in gdf.columns:
        gdf["source_id"] = np.arange(1, len(gdf) + 1, dtype=np.int64)
    return gdf


def ensure_target_crs(gdf):
    """Ensure the input frame is in EPSG:32616."""
    gdf = gdf.copy()
    if gdf.crs is None:
        return gdf.set_crs(TARGET_CRS)
    try:
        if not gdf.crs.equals(TARGET_CRS):
            return gdf.to_crs(TARGET_CRS)
    except Exception:
        if str(gdf.crs) != TARGET_CRS_STRING:
            return gdf.to_crs(TARGET_CRS)
    return gdf


def is_missing_value(value):
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def source_id_sort_key(value):
    """Sort numerically when possible, otherwise lexicographically; missing last."""
    if is_missing_value(value):
        return (2, "")
    try:
        number = float(value)
        if math.isfinite(number):
            return (0, number)
    except (TypeError, ValueError):
        pass
    return (1, str(value))


def choose_smallest_source_id(values):
    valid = [value for value in values if not is_missing_value(value)]
    if not valid:
        return None
    return min(valid, key=source_id_sort_key)


def geometry_distance_array(blocks, geom):
    """Return planar distances from one parcel geometry to all block geometries."""
    try:
        distances = blocks.geometry.distance(geom)
        return np.asarray(distances, dtype="float64")
    except Exception:
        result = np.empty(len(blocks), dtype="float64")
        for i, block_geom in enumerate(blocks.geometry):
            if block_geom is None or block_geom.is_empty:
                result[i] = np.nan
            else:
                result[i] = block_geom.distance(geom)
        return result


def main():
    parcels = read_first_layer(PARCELS_PATH)
    blocks = read_first_layer(BLOCKS_PATH)

    parcels = ensure_source_id(parcels)
    blocks = ensure_source_id(blocks)

    parcels = ensure_target_crs(parcels)
    blocks = ensure_target_crs(blocks)

    # Keep only landuse == 0 parcels, preserving source row order.
    if "landuse" not in parcels.columns:
        parcels0 = parcels.iloc[0:0].copy()
    else:
        landuse_numeric = pd.to_numeric(parcels["landuse"], errors="coerce")
        parcels0 = parcels.loc[landuse_numeric == 0].copy()

    block_geometries = blocks.geometry.to_numpy()
    block_source_ids = blocks["source_id"].to_numpy()

    parcel_areas = []
    nearest_ids = []
    nearest_distances = []

    for geom in parcels0.geometry:
        if geom is None:
            parcel_areas.append(np.nan)
            nearest_ids.append(None)
            nearest_distances.append(np.nan)
            continue

        parcel_areas.append(float(geom.area))

        if geom.is_empty or len(block_geometries) == 0:
            nearest_ids.append(None)
            nearest_distances.append(np.nan)
            continue

        distances = geometry_distance_array(blocks, geom)
        valid = np.isfinite(distances)

        if not np.any(valid):
            nearest_ids.append(None)
            nearest_distances.append(np.nan)
            continue

        minimum_distance = float(np.min(distances[valid]))
        candidate_positions = np.flatnonzero(valid & (distances == minimum_distance))
        candidate_ids = [block_source_ids[pos] for pos in candidate_positions]

        nearest_ids.append(choose_smallest_source_id(candidate_ids))
        nearest_distances.append(minimum_distance)

    base = parcels0.reset_index(drop=True)

    if len(base) == 0:
        source_dtype = parcels["source_id"].dtype if "source_id" in parcels.columns else "int64"
        nearest_dtype = blocks["source_id"].dtype if "source_id" in blocks.columns else "int64"

        result = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype=source_dtype),
                "parcel_area_m2": pd.Series([], dtype="float64"),
                "nearest_id": pd.Series([], dtype=nearest_dtype),
                "nearest_distance": pd.Series([], dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )
    else:
        result = base[["source_id"]].copy()
        result["parcel_area_m2"] = parcel_areas
        result["nearest_id"] = nearest_ids
        result["nearest_distance"] = nearest_distances
        result = result[
            ["source_id", "parcel_area_m2", "nearest_id", "nearest_distance"]
        ]
        result = gpd.GeoDataFrame(
            result,
            geometry=base.geometry,
            crs=TARGET_CRS,
        )

    result["parcel_area_m2"] = pd.to_numeric(
        result["parcel_area_m2"], errors="coerce"
    ).astype("float64")
    result["nearest_distance"] = pd.to_numeric(
        result["nearest_distance"], errors="coerce"
    ).astype("float64")

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    result.to_file(
        OUTPUT_PATH,
        layer=OUTPUT_LAYER,
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()