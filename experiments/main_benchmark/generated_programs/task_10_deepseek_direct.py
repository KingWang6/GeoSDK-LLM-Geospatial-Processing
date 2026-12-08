import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, MultiLineString
from shapely.ops import unary_union

INPUT_CAMPUS = "inputs/resource_000.gpkg"
INPUT_GREEN = "inputs/resource_001.gpkg"
INPUT_ROADS = "inputs/resource_002.gpkg"
OUTPUT = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
BUFFER_M = 50.0


def collect_polygons(geom):
    if geom is None or geom.is_empty:
        return []
    gt = geom.geom_type
    if gt == "Polygon":
        return [geom]
    if gt == "MultiPolygon":
        return [g for g in geom.geoms if not g.is_empty]
    if gt == "GeometryCollection":
        parts = []
        for g in geom.geoms:
            parts.extend(collect_polygons(g))
        return parts
    return []


def collect_lines(geom):
    if geom is None or geom.is_empty:
        return []
    gt = geom.geom_type
    if gt == "LineString":
        return [geom]
    if gt == "LinearRing":
        return [LineString(list(geom.coords))]
    if gt == "MultiLineString":
        return [g for g in geom.geoms if not g.is_empty]
    if gt == "GeometryCollection":
        parts = []
        for g in geom.geoms:
            parts.extend(collect_lines(g))
        return parts
    return []


def union_geometries(geoms):
    clean = [g for g in geoms if g is not None and not g.is_empty]
    if not clean:
        return None
    return unary_union(clean)


def main():
    out_dir = os.path.dirname(OUTPUT)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)

    campus = gpd.read_file(INPUT_CAMPUS, engine="pyogrio")
    green = gpd.read_file(INPUT_GREEN, engine="pyogrio")
    roads = gpd.read_file(INPUT_ROADS, engine="pyogrio")

    road_source_ids = np.arange(len(roads), dtype=np.int64)

    campus = campus.to_crs(TARGET_CRS)
    green = green.to_crs(TARGET_CRS)
    roads = roads.to_crs(TARGET_CRS)

    campus_union = union_geometries(list(campus.geometry))

    green_parts = []
    if campus_union is not None:
        for g in green.geometry:
            if g is None or g.is_empty:
                continue
            inter = g.intersection(campus_union)
            green_parts.extend(collect_polygons(inter))

    green_buffers = []
    for poly in green_parts:
        if poly is not None and not poly.is_empty and poly.area > 0.0:
            green_buffers.append(poly.buffer(BUFFER_M))

    green_buffer_union = union_geometries(green_buffers)

    records = []
    out_geoms = []

    if campus_union is not None:
        for sid, road_geom in zip(road_source_ids, roads.geometry):
            if road_geom is None or road_geom.is_empty:
                continue

            inter = road_geom.intersection(campus_union)
            inner_lines = collect_lines(inter)
            if not inner_lines:
                continue

            total_m = float(sum(line.length for line in inner_lines))
            if total_m <= 0.0:
                continue

            inner_geom = MultiLineString(inner_lines)

            near_m = 0.0
            if green_buffer_union is not None:
                near_inter = inner_geom.intersection(green_buffer_union)
                near_lines = collect_lines(near_inter)
                near_m = float(sum(line.length for line in near_lines))

            near_m = max(0.0, min(near_m, total_m))
            outside_m = max(0.0, total_m - near_m)
            near_ratio = near_m / total_m

            records.append({
                "source_id": int(sid),
                "total_m": total_m,
                "near_green_m": near_m,
                "outside_m": outside_m,
                "near_ratio": near_ratio,
            })
            out_geoms.append(inner_geom)

    if records:
        out = gpd.GeoDataFrame(records, geometry=out_geoms, crs=TARGET_CRS)
    else:
        out = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype="int64"),
                "total_m": pd.Series([], dtype="float64"),
                "near_green_m": pd.Series([], dtype="float64"),
                "outside_m": pd.Series([], dtype="float64"),
                "near_ratio": pd.Series([], dtype="float64"),
            },
            geometry=gpd.GeoSeries([], dtype="geometry"),
            crs=TARGET_CRS,
        )

    out = out[[
        "source_id",
        "total_m",
        "near_green_m",
        "outside_m",
        "near_ratio",
        "geometry",
    ]]

    out.to_file(
        OUTPUT,
        layer="result",
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )


if __name__ == "__main__":
    main()