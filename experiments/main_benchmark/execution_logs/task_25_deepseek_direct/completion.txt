import os
import math
from pathlib import Path

import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, MultiLineString, GeometryCollection, LinearRing
from shapely.ops import unary_union

INPUT_REACH15 = "inputs/resource_000.gpkg"
INPUT_REACH30 = "inputs/resource_001.gpkg"
INPUT_REACH45 = "inputs/resource_002.gpkg"
INPUT_BUS = "inputs/resource_003.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def extract_lines(geom):
    """Recursively extract LineString components from a Shapely geometry."""
    if geom is None or geom.is_empty:
        return []

    gt = geom.geom_type
    if gt == "LineString":
        return [geom]
    if gt == "LinearRing":
        return [LineString(geom.coords)]
    if gt == "MultiLineString":
        return [g for g in geom.geoms if g is not None and not g.is_empty]
    if gt == "GeometryCollection":
        parts = []
        for g in geom.geoms:
            parts.extend(extract_lines(g))
        return parts
    if hasattr(geom, "geoms"):
        parts = []
        for g in geom.geoms:
            parts.extend(extract_lines(g))
        return parts
    return []


def union_polygon_geometries(gdf):
    geoms = [g for g in gdf.geometry if g is not None and not g.is_empty]
    if not geoms:
        return None
    return unary_union(geoms)


def difference_safe(a, b):
    if a is None or a.is_empty:
        return None
    if b is None or b.is_empty:
        return a
    return a.difference(b)


def union_safe(a, b):
    if a is None or a.is_empty:
        return b
    if b is None or b.is_empty:
        return a
    return unary_union([a, b])


def as_int_id(value, fallback):
    try:
        if pd.isna(value):
            return int(fallback)
    except Exception:
        pass
    try:
        f = float(value)
        if math.isfinite(f) and float(f).is_integer():
            return int(f)
    except Exception:
        pass
    return value


def main():
    out_path = Path(OUTPUT_PATH)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()

    reach15 = gpd.read_file(INPUT_REACH15)
    reach30 = gpd.read_file(INPUT_REACH30)
    reach45 = gpd.read_file(INPUT_REACH45)
    bus = gpd.read_file(INPUT_BUS)

    reach15 = reach15.to_crs(TARGET_CRS)
    reach30 = reach30.to_crs(TARGET_CRS)
    reach45 = reach45.to_crs(TARGET_CRS)
    bus = bus.to_crs(TARGET_CRS)

    u15 = union_polygon_geometries(reach15)
    u30 = union_polygon_geometries(reach30)
    u45 = union_polygon_geometries(reach45)

    a15 = u15
    a30 = difference_safe(u30, u15)
    union15_30 = union_safe(u15, u30)
    a45 = difference_safe(u45, union15_30)

    bands = [
        (15, a15),
        (30, a30),
        (45, a45),
    ]

    if "source_id" not in bus.columns:
        bus["source_id"] = range(len(bus))

    records = []

    for band_id, band_geom in bands:
        if band_geom is None or band_geom.is_empty:
            continue

        grouped_parts = {}

        for row_idx, row in bus.iterrows():
            line_geom = row.geometry
            if line_geom is None or line_geom.is_empty:
                continue

            intersection = line_geom.intersection(band_geom)
            parts = extract_lines(intersection)
            parts = [p for p in parts if p is not None and not p.is_empty and p.length > 0.0]
            if not parts:
                continue

            sid = as_int_id(row["source_id"], row_idx)
            grouped_parts.setdefault(sid, []).extend(parts)

        for sid, parts in grouped_parts.items():
            if not parts:
                continue

            merged = unary_union(parts)
            lines = extract_lines(merged)
            lines = [p for p in lines if p is not None and not p.is_empty and p.length > 0.0]
            if not lines:
                continue

            geom = MultiLineString(lines)
            inside_length = float(geom.length)
            if inside_length <= 0.0:
                continue

            records.append(
                {
                    "band_id": int(band_id),
                    "source_id": sid,
                    "inside_length_m": inside_length,
                    "geometry": geom,
                }
            )

    columns = ["band_id", "source_id", "inside_length_m", "geometry"]

    if records:
        result = gpd.GeoDataFrame(records, columns=columns, geometry="geometry", crs=TARGET_CRS)
        result = result.sort_values(["band_id", "source_id"]).reset_index(drop=True)
    else:
        result = gpd.GeoDataFrame(
            {
                "band_id": pd.Series(dtype="int64"),
                "source_id": pd.Series(dtype="int64"),
                "inside_length_m": pd.Series(dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )

    result = result[columns]
    result.to_file(out_path, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()