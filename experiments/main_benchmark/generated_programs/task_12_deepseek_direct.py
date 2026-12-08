#!/usr/bin/env python3
import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union
from shapely.geometry import GeometryCollection

try:
    from shapely.validation import make_valid
except Exception:
    make_valid = None

INPUT_PATHS = {
    "campus": "inputs/resource_000.gpkg",
    "green": "inputs/resource_001.gpkg",
    "water": "inputs/resource_002.gpkg",
    "sports": "inputs/resource_003.gpkg",
}
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_CRS = "EPSG:32650"
BUFFER_DISTANCE = 50.0
BUFFER_QUAD_SEGS = 16


def safe_geom(geom):
    if geom is None:
        return None
    if geom.is_empty:
        return geom
    if not geom.is_valid:
        try:
            if make_valid is not None:
                repaired = make_valid(geom)
                if repaired is not None and not repaired.is_empty:
                    return repaired
        except Exception:
            pass
        try:
            repaired = geom.buffer(0)
            if repaired is not None and not repaired.is_empty:
                return repaired
        except Exception:
            pass
    return geom


def union_geometries(geoms):
    valid = []
    for geom in geoms:
        g = safe_geom(geom)
        if g is not None and not g.is_empty:
            valid.append(g)
    if not valid:
        return GeometryCollection()
    if len(valid) == 1:
        return valid[0]
    try:
        return unary_union(valid)
    except Exception:
        result = valid[0]
        for g in valid[1:]:
            result = result.union(g)
        return result


def sid_is_smaller(a, b):
    if b is None:
        return True
    try:
        return a < b
    except TypeError:
        return str(a) < str(b)


def build_id_series(values, source_series):
    all_present = all(v is not None for v in values)

    if all_present:
        try:
            if pd.api.types.is_integer_dtype(source_series):
                return pd.Series(values, dtype="int64")
            if pd.api.types.is_float_dtype(source_series):
                return pd.Series(values, dtype="float64")
        except Exception:
            pass
        return pd.Series(values)

    if pd.api.types.is_integer_dtype(source_series):
        return pd.Series(values, dtype="Int64")
    if pd.api.types.is_float_dtype(source_series):
        return pd.Series(values, dtype="Float64")
    return pd.Series(values, dtype=object)


def read_vector(path):
    return gpd.read_file(path, engine="pyogrio")


def main():
    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    campus = read_vector(INPUT_PATHS["campus"])
    green = read_vector(INPUT_PATHS["green"])
    water = read_vector(INPUT_PATHS["water"])
    sports = read_vector(INPUT_PATHS["sports"])

    if "source_id" not in sports.columns:
        sports = sports.copy()
        sports["source_id"] = np.arange(len(sports), dtype=np.int64)

    if "source_id" not in water.columns:
        water = water.copy()
        water["source_id"] = np.arange(len(water), dtype=np.int64)

    campus_p = campus.to_crs(OUTPUT_CRS)
    green_p = green.to_crs(OUTPUT_CRS)
    water_p = water.to_crs(OUTPUT_CRS)
    sports_p = sports.to_crs(OUTPUT_CRS)

    campus_union = union_geometries(campus_p.geometry)
    green_union = union_geometries(green_p.geometry)

    if green_union.is_empty or campus_union.is_empty:
        green_in_campus = GeometryCollection()
    else:
        try:
            green_in_campus = green_union.intersection(campus_union)
        except Exception:
            green_in_campus = GeometryCollection()

    water_candidates = []

    if not campus_union.is_empty:
        grouped = water_p.groupby("source_id", sort=False, dropna=False)
        for water_id, group in grouped:
            if pd.isna(water_id):
                continue

            water_geom = union_geometries(group.geometry)
            if water_geom.is_empty:
                continue

            try:
                water_in_campus = water_geom.intersection(campus_union)
            except Exception:
                water_in_campus = GeometryCollection()

            if water_in_campus.is_empty:
                continue

            try:
                if water_in_campus.area <= 0.0:
                    continue
            except Exception:
                continue

            water_candidates.append((water_id, water_in_campus))

    green_areas = []
    nearest_water_ids = []
    water_distances = []

    for facility_geom in sports_p.geometry:
        geom = safe_geom(facility_geom)

        if geom is None or geom.is_empty:
            green_areas.append(0.0)
            nearest_water_ids.append(None)
            water_distances.append(np.nan)
            continue

        try:
            facility_buffer = geom.buffer(
                BUFFER_DISTANCE, quad_segs=BUFFER_QUAD_SEGS
            )
        except TypeError:
            try:
                facility_buffer = geom.buffer(
                    BUFFER_DISTANCE, resolution=BUFFER_QUAD_SEGS
                )
            except Exception:
                facility_buffer = geom.buffer(BUFFER_DISTANCE)

        if green_in_campus.is_empty or facility_buffer.is_empty:
            green_area = 0.0
        else:
            try:
                green_in_buffer = green_in_campus.intersection(facility_buffer)
                green_area = (
                    float(green_in_buffer.area)
                    if not green_in_buffer.is_empty
                    else 0.0
                )
            except Exception:
                green_area = 0.0

        best_id = None
        best_distance = None

        for water_id, water_geom in water_candidates:
            try:
                distance = float(geom.distance(water_geom))
            except Exception:
                continue

            if not np.isfinite(distance):
                continue

            if (
                best_distance is None
                or distance < best_distance
                or (
                    distance == best_distance
                    and sid_is_smaller(water_id, best_id)
                )
            ):
                best_distance = distance
                best_id = water_id

        green_areas.append(green_area)
        nearest_water_ids.append(best_id)
        water_distances.append(
            best_distance if best_distance is not None else np.nan
        )

    result = gpd.GeoDataFrame(
        {
            "source_id": sports_p["source_id"].values,
            "green50_m2": np.asarray(green_areas, dtype=float),
            "nearest_water_id": build_id_series(
                nearest_water_ids, water_p["source_id"]
            ),
            "water_dist_m": np.asarray(water_distances, dtype=float),
        },
        geometry=sports_p.geometry.values,
        crs=OUTPUT_CRS,
    )

    result.to_file(
        OUTPUT_PATH,
        layer="result",
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )


if __name__ == "__main__":
    main()