import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, GeometryCollection, box
from shapely.ops import unary_union

INPUT_DISTRICT = "inputs/resource_000.gpkg"
INPUT_BUS = "inputs/resource_001.gpkg"
INPUT_METRO = "inputs/resource_002.gpkg"
OUTPUT = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
NEAR_DISTANCE_M = 400.0


def read_vector(path):
    return gpd.read_file(path, engine="pyogrio")


def to_target_crs(gdf):
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf.to_crs(TARGET_CRS)


def is_na(value):
    try:
        return bool(pd.isna(value))
    except Exception:
        return False


def extract_line_parts(geom):
    if geom is None or geom.is_empty:
        return []

    geom_type = geom.geom_type

    if geom_type in ("LineString", "LinearRing"):
        return [geom]

    if geom_type == "MultiLineString":
        return list(geom.geoms)

    if geom_type == "GeometryCollection":
        parts = []
        for sub_geom in geom.geoms:
            parts.extend(extract_line_parts(sub_geom))
        return parts

    return []


def clip_line_parts(geom, zone_union):
    if geom is None or geom.is_empty:
        return []

    if zone_union is None or zone_union.is_empty:
        return []

    try:
        clipped = geom.intersection(zone_union)
    except Exception:
        return []

    return extract_line_parts(clipped)


def count_near_metro(route_geom, metro_gdf, metro_geoms, metro_ids, threshold):
    if route_geom is None or route_geom.is_empty:
        return 0

    if len(metro_gdf) == 0:
        return 0

    minx, miny, maxx, maxy = route_geom.bounds
    query_box = box(
        minx - threshold,
        miny - threshold,
        maxx + threshold,
        maxy + threshold,
    )

    try:
        candidate_idx = metro_gdf.sindex.query(query_box)
    except Exception:
        candidate_idx = range(len(metro_gdf))

    seen = set()
    eps = 1e-9

    for idx in candidate_idx:
        point = metro_geoms[int(idx)]

        if point is None or point.is_empty:
            continue

        try:
            distance = route_geom.distance(point)
        except Exception:
            continue

        if distance <= threshold + eps:
            source_id = metro_ids[int(idx)]
            if not is_na(source_id):
                seen.add(source_id)

    return len(seen)


def main():
    district = read_vector(INPUT_DISTRICT)
    bus_routes = read_vector(INPUT_BUS)
    metro = read_vector(INPUT_METRO)

    district = to_target_crs(district)
    bus_routes = to_target_crs(bus_routes)
    metro = to_target_crs(metro)

    district_geoms = [
        geom for geom in district.geometry
        if geom is not None and not geom.is_empty
    ]

    if district_geoms:
        zone_union = unary_union(district_geoms)
    else:
        zone_union = GeometryCollection()

    metro_geoms = list(metro.geometry)
    if "source_id" in metro.columns:
        metro_ids = list(metro["source_id"])
    else:
        metro_ids = [None] * len(metro)

    groups = {}
    order = []

    for _, row in bus_routes.iterrows():
        source_id = row["source_id"]
        key = None if is_na(source_id) else source_id

        if key not in groups:
            groups[key] = {
                "source_id": key,
                "lines": [],
            }
            order.append(key)

        groups[key]["lines"].extend(
            clip_line_parts(row.geometry, zone_union)
        )

    rows = []
    geoms = []

    for key in order:
        lines = groups[key]["lines"]

        if lines:
            try:
                route_geom = unary_union(lines)
            except Exception:
                route_geom = unary_union([
                    geom for geom in lines
                    if geom is not None and not geom.is_empty
                ])
        else:
            route_geom = LineString()

        if route_geom is None:
            route_geom = LineString()

        inside_length_m = (
            float(route_geom.length)
            if not route_geom.is_empty
            else 0.0
        )

        near_metro_count = count_near_metro(
            route_geom,
            metro,
            metro_geoms,
            metro_ids,
            NEAR_DISTANCE_M,
        )

        rows.append({
            "source_id": groups[key]["source_id"],
            "inside_length_m": inside_length_m,
            "near_metro_count": int(near_metro_count),
        })
        geoms.append(route_geom)

    if rows:
        result = gpd.GeoDataFrame(rows, geometry=geoms, crs=TARGET_CRS)
    else:
        result = gpd.GeoDataFrame(
            {
                "source_id": [],
                "inside_length_m": [],
                "near_metro_count": [],
            },
            geometry=[],
            crs=TARGET_CRS,
        )

    result = result[
        ["source_id", "inside_length_m", "near_metro_count", "geometry"]
    ]

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)

    result.to_file(
        OUTPUT,
        layer="result",
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )


if __name__ == "__main__":
    main()