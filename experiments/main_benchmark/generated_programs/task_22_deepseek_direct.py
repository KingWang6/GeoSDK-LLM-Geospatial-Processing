import os
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union
from shapely.geometry import MultiLineString


def union_geoms(geoms):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return None
    return unary_union(geoms)


def line_parts(geom):
    if geom is None or geom.is_empty:
        return []

    geom_type = geom.geom_type
    if geom_type in ("LineString", "LinearRing"):
        return [geom]
    if geom_type == "MultiLineString":
        return [p for p in geom.geoms if p is not None and not p.is_empty]
    if geom_type == "GeometryCollection":
        parts = []
        for part in geom.geoms:
            parts.extend(line_parts(part))
        return parts
    return []


def as_line_geometry(geom, tolerance=1e-12):
    parts = []
    for part in line_parts(geom):
        if part is not None and (not part.is_empty) and part.length > tolerance:
            parts.append(part)

    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    return MultiLineString(parts)


def main():
    roads_path = "inputs/resource_000.gpkg"
    campus_path = "inputs/resource_001.gpkg"
    sports_path = "inputs/resource_002.gpkg"
    output_path = "outputs/result.gpkg"

    roads = gpd.read_file(roads_path)
    campus = gpd.read_file(campus_path)
    sports = gpd.read_file(sports_path)

    target_crs = "EPSG:32650"

    if roads.crs is not None:
        roads = roads.to_crs(target_crs)
    if campus.crs is not None:
        campus = campus.to_crs(target_crs)
    if sports.crs is not None:
        sports = sports.to_crs(target_crs)

    campus_union = union_geoms(campus.geometry.tolist())

    sport_buffer_parts = []
    for geom in sports.geometry.tolist():
        if geom is None or geom.is_empty:
            continue
        try:
            buffered = geom.buffer(100.0)
        except Exception:
            continue
        if buffered is not None and not buffered.is_empty:
            sport_buffer_parts.append(buffered)

    sport_buffer_union = union_geoms(sport_buffer_parts)

    records = []

    if campus_union is not None and not campus_union.is_empty:
        work_roads = roads[roads.geometry.notna() & ~roads.geometry.is_empty].copy()

        try:
            work_roads = work_roads.sort_values(by="source_id", kind="mergesort")
        except Exception:
            pass

        for source_id, group in work_roads.groupby("source_id", sort=False, dropna=False):
            road_union = union_geoms(group.geometry.tolist())
            if road_union is None or road_union.is_empty:
                continue

            try:
                clipped_raw = road_union.intersection(campus_union)
            except Exception:
                try:
                    clipped_raw = road_union.buffer(0).intersection(campus_union.buffer(0))
                except Exception:
                    continue

            clipped = as_line_geometry(clipped_raw)
            if clipped is None:
                continue

            inside_length_m = float(clipped.length)
            if inside_length_m <= 1e-12:
                continue

            if sport_buffer_union is not None and not sport_buffer_union.is_empty:
                try:
                    near_raw = clipped.intersection(sport_buffer_union)
                except Exception:
                    try:
                        near_raw = clipped.buffer(0).intersection(sport_buffer_union.buffer(0))
                    except Exception:
                        near_raw = None

                if near_raw is None or near_raw.is_empty:
                    near_sport_length_m = 0.0
                else:
                    near_sport_length_m = float(near_raw.length)
            else:
                near_sport_length_m = 0.0

            near_ratio = near_sport_length_m / inside_length_m if inside_length_m > 0 else None

            records.append(
                {
                    "source_id": source_id,
                    "inside_length_m": inside_length_m,
                    "near_sport_length_m": near_sport_length_m,
                    "near_ratio": near_ratio,
                    "geometry": clipped,
                }
            )

    if records:
        result = gpd.GeoDataFrame(records, geometry="geometry", crs=target_crs)
        result = result[
            [
                "source_id",
                "inside_length_m",
                "near_sport_length_m",
                "near_ratio",
                "geometry",
            ]
        ]
    else:
        result = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "inside_length_m": pd.Series(dtype="float64"),
                "near_sport_length_m": pd.Series(dtype="float64"),
                "near_ratio": pd.Series(dtype="float64"),
            },
            geometry=gpd.GeoSeries([], dtype="geometry", crs=target_crs),
            crs=target_crs,
        )

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    if os.path.exists(output_path):
        os.remove(output_path)

    result.to_file(output_path, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()