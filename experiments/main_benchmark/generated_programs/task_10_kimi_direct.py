import os
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
from shapely.ops import unary_union, linemerge

INPUT_PATHS = {
    "campus": "inputs/resource_000.gpkg",
    "campus_roads": "inputs/resource_002.gpkg",
    "green": "inputs/resource_001.gpkg",
}
OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
BUFFER_DIST = 50.0


def safe_lines(geom):
    if geom is None or geom.is_empty:
        return shapely.GeometryCollection()
    geom = shapely.make_valid(geom)
    merged = linemerge(geom)
    return merged if not merged.is_empty else shapely.GeometryCollection()


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    campus = gpd.read_file(INPUT_PATHS["campus"])
    roads = gpd.read_file(INPUT_PATHS["campus_roads"])
    green = gpd.read_file(INPUT_PATHS["green"])

    # source_id: original zero-based row number
    if "source_id" not in roads.columns:
        roads["source_id"] = roads.index.astype(int)
    else:
        roads["source_id"] = roads["source_id"].astype(int)

    # Campus boundary union in input CRS
    campus_union = unary_union(campus.geometry.values)
    campus_union = shapely.make_valid(campus_union)

    # Restrict roads and green to campus interior
    roads["geometry"] = roads.geometry.intersection(campus_union)
    roads = roads[~roads.geometry.is_empty].copy()

    green["geometry"] = green.geometry.intersection(campus_union)
    green = green[~green.geometry.is_empty].copy()

    if roads.empty:
        empty = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype=int),
                "total_m": pd.Series(dtype=float),
                "near_green_m": pd.Series(dtype=float),
                "outside_m": pd.Series(dtype=float),
                "near_ratio": pd.Series(dtype=float),
            },
            geometry=gpd.GeoSeries(crs=TARGET_CRS),
        )
        empty.to_file(OUTPUT_PATH, driver="GPKG", layer="result")
        return

    # Reproject to UTM for planar length and buffer calculations
    roads_utm = roads.to_crs(TARGET_CRS).copy()
    green_utm = green.to_crs(TARGET_CRS).copy()

    # 50 m buffer of on-campus green spaces, unioned to avoid double counting
    green_buffers = green_utm.geometry.buffer(BUFFER_DIST)
    buffer_union = unary_union(green_buffers.values)
    buffer_union = shapely.make_valid(buffer_union)

    # Keep only the on-campus line geometry
    roads_utm["geometry"] = roads_utm.geometry.apply(safe_lines)
    roads_utm = roads_utm[~roads_utm.geometry.is_empty].copy()

    # Length calculations
    total_m = roads_utm.geometry.length.astype(float)
    near_m = roads_utm.geometry.intersection(buffer_union).length.astype(float)

    # Guard against tiny floating-point overshoot
    near_m = np.minimum(near_m, total_m)
    outside_m = total_m - near_m
    near_ratio = np.where(total_m > 0, near_m / total_m, np.nan)

    roads_utm["total_m"] = total_m
    roads_utm["near_green_m"] = near_m
    roads_utm["outside_m"] = outside_m
    roads_utm["near_ratio"] = near_ratio

    out = roads_utm[
        ["source_id", "total_m", "near_green_m", "outside_m", "near_ratio", "geometry"]
    ].copy()

    out.to_file(OUTPUT_PATH, driver="GPKG", layer="result", crs=TARGET_CRS)


if __name__ == "__main__":
    main()