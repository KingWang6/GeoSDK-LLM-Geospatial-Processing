import os
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
from shapely.ops import unary_union
from shapely.geometry import GeometryCollection

INPUT_CAMPUS = "inputs/resource_000.gpkg"
INPUT_SPORTS = "inputs/resource_001.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "uncovered_patches"
TARGET_CRS = "EPSG:32650"
BUFFER_DISTANCE = 150.0


def make_valid_geometry(geom):
    """Return a valid geometry when possible."""
    if geom is None or geom.is_empty:
        return geom
    if geom.is_valid:
        return geom
    try:
        from shapely import make_valid as _make_valid
        return _make_valid(geom)
    except Exception:
        try:
            return geom.buffer(0)
        except Exception:
            return geom


def normalized_wkb(geom):
    """Normalized WKB used as a stable tie-breaker."""
    try:
        from shapely import normalize as _normalize
        normalized = _normalize(geom)
    except Exception:
        try:
            normalized = geom.normalize()
            if normalized is None:
                normalized = geom
        except Exception:
            normalized = geom
    try:
        return normalized.wkb
    except Exception:
        return geom.wkb


def polygon_parts(geom):
    """Recursively extract polygon parts from any geometry."""
    if geom is None or geom.is_empty:
        return []
    geom_type = geom.geom_type
    if geom_type == "Polygon":
        return [geom]
    if geom_type == "MultiPolygon":
        return list(geom.geoms)
    if geom_type == "GeometryCollection":
        parts = []
        for sub_geom in geom.geoms:
            parts.extend(polygon_parts(sub_geom))
        return parts
    return []


def main():
    campus = gpd.read_file(INPUT_CAMPUS)
    sports = gpd.read_file(INPUT_SPORTS)

    campus = campus.to_crs(TARGET_CRS)
    sports = sports.to_crs(TARGET_CRS)

    campus_geoms = [
        make_valid_geometry(geom)
        for geom in campus.geometry
        if geom is not None and not geom.is_empty
    ]
    if campus_geoms:
        campus_union = unary_union(campus_geoms)
        campus_union = make_valid_geometry(campus_union)
        try:
            campus_union = unary_union([campus_union])
        except Exception:
            pass
    else:
        campus_union = GeometryCollection()

    sports_geoms = [
        make_valid_geometry(geom)
        for geom in sports.geometry
        if geom is not None and not geom.is_empty
    ]

    if sports_geoms:
        buffered_geoms = [geom.buffer(BUFFER_DISTANCE) for geom in sports_geoms]
        buffer_union = unary_union(buffered_geoms)
        buffer_union = make_valid_geometry(buffer_union)
    else:
        buffer_union = GeometryCollection()

    if campus_union.is_empty:
        campus_m2 = 0.0
        uncovered = GeometryCollection()
    else:
        campus_m2 = float(campus_union.area)
        if buffer_union.is_empty:
            covered = GeometryCollection()
        else:
            covered = buffer_union.intersection(campus_union)
            covered = make_valid_geometry(covered)

        uncovered = campus_union.difference(covered)
        uncovered = make_valid_geometry(uncovered)
        try:
            uncovered = unary_union([uncovered])
        except Exception:
            pass

    if uncovered is None or uncovered.is_empty:
        uncovered_total_m2 = 0.0
        patches = []
    else:
        uncovered_total_m2 = float(uncovered.area)
        patches = [
            geom
            for geom in polygon_parts(uncovered)
            if geom is not None and not geom.is_empty and geom.area > 0.0
        ]

    patches.sort(
        key=lambda geom: (
            float(geom.bounds[0]),
            float(geom.bounds[1]),
            float(geom.bounds[2]),
            float(geom.bounds[3]),
            normalized_wkb(geom),
        )
    )

    if campus_m2 > 0.0:
        covered_ratio = (campus_m2 - uncovered_total_m2) / campus_m2
        covered_ratio = float(max(0.0, min(1.0, covered_ratio)))
    else:
        covered_ratio = np.nan

    records = []
    geometries = []
    for index, patch in enumerate(patches, start=1):
        records.append(
            {
                "patch_id": int(index),
                "patch_m2": float(patch.area),
                "uncovered_total_m2": uncovered_total_m2,
                "campus_m2": campus_m2,
                "covered_ratio": covered_ratio,
            }
        )
        geometries.append(patch)

    if records:
        result = gpd.GeoDataFrame(records, geometry=geometries, crs=TARGET_CRS)
    else:
        result = gpd.GeoDataFrame(
            {
                "patch_id": pd.Series([], dtype="int64"),
                "patch_m2": pd.Series([], dtype="float64"),
                "uncovered_total_m2": pd.Series([], dtype="float64"),
                "campus_m2": pd.Series([], dtype="float64"),
                "covered_ratio": pd.Series([], dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if result.empty:
        try:
            import pyogrio
            pyogrio.write_dataframe(
                result,
                OUTPUT_PATH,
                driver="GPKG",
                layer=OUTPUT_LAYER,
                geometry_type="Polygon",
            )
        except Exception:
            result.to_file(OUTPUT_PATH, driver="GPKG", layer=OUTPUT_LAYER)
    else:
        try:
            result.to_file(
                OUTPUT_PATH,
                driver="GPKG",
                layer=OUTPUT_LAYER,
                engine="pyogrio",
            )
        except Exception:
            result.to_file(OUTPUT_PATH, driver="GPKG", layer=OUTPUT_LAYER)


if __name__ == "__main__":
    main()