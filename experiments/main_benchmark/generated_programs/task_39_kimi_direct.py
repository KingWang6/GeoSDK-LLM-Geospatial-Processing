import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import Point, LineString
from shapely.ops import split


INPUT_PATHS = {
    "bus_routes": "inputs/resource_000.gpkg",
    "dsm_nj": "inputs/resource_001.tif",
    "aoi_nj": "inputs/resource_002.gpkg",
}
OUTPUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
SAMPLE_INTERVAL_M = 30.0
TOL = 1e-6


def sample_distances(length, interval):
    """Return distances from part start including start (0) and end.
    End is not duplicated when it falls exactly on an interval."""
    if length <= 0:
        return []
    n = int(length // interval)
    dists = [i * interval for i in range(n + 1)]
    if length - dists[-1] > TOL:
        dists.append(length)
    return dists


def clip_line_to_polygon(line, polygon):
    """Clip a LineString to a polygon, splitting only at boundary crossings.
    Returns inside (or boundary) parts as LineStrings in order along the line."""
    if line.is_empty or not line.intersects(polygon):
        return []

    boundary = polygon.boundary
    try:
        split_geom = split(line, boundary)
    except Exception:
        split_geom = line

    parts = []
    for geom in getattr(split_geom, "geoms", [split_geom]):
        if geom.geom_type != "LineString" or geom.length == 0:
            continue
        if polygon.covers(geom):
            parts.append(geom)

    if not parts and polygon.covers(line):
        parts = [line]

    return parts


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    bus = gpd.read_file(INPUT_PATHS["bus_routes"])
    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"])

    # source_id is the original zero-based row index
    bus = bus.reset_index(drop=True)
    bus["source_id"] = bus.index.astype(int)

    bus_utm = bus.to_crs(TARGET_CRS)
    aoi_utm = aoi.to_crs(TARGET_CRS)
    aoi_union = aoi_utm.geometry.unary_union

    rows = []

    for _, feat in bus_utm.iterrows():
        source_id = int(feat["source_id"])
        geom = feat.geometry

        if geom is None or geom.is_empty:
            continue

        lines = (
            [geom]
            if geom.geom_type == "LineString"
            else list(geom.geoms)
            if geom.geom_type == "MultiLineString"
            else []
        )

        for line in lines:
            if line.is_empty or line.length == 0:
                continue

            parts = clip_line_to_polygon(line, aoi_union)
            if not parts:
                continue

            # Determine original order along the line by start chainage
            part_infos = []
            for part in parts:
                start_chainage = line.project(Point(part.coords[0]))
                part_infos.append(
                    {"geom": part, "start_chainage": start_chainage}
                )

            part_infos.sort(key=lambda info: info["start_chainage"])
            for i, info in enumerate(part_infos):
                info["orig_idx"] = i

            # Final ordering: oriented endpoint lexicographic,
            # tie-break by original order / original chainage
            def sort_key(info):
                g = info["geom"]
                sx, sy = g.coords[0]
                ex, ey = g.coords[-1]
                return (
                    sx,
                    sy,
                    ex,
                    ey,
                    info["orig_idx"],
                    info["start_chainage"],
                )

            part_infos.sort(key=sort_key)

            for part_id, info in enumerate(part_infos):
                part = info["geom"]
                length = part.length
                if length <= 0:
                    continue

                for d in sample_distances(length, SAMPLE_INTERVAL_M):
                    pt = part.interpolate(d)
                    rows.append(
                        {
                            "source_id": source_id,
                            "part_id": part_id,
                            "chainage_m": float(d),
                            "geometry": pt,
                        }
                    )

    if not rows:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "height_m": pd.Series(dtype="float64"),
                "delta_height_m": pd.Series(dtype="float64"),
                "geometry": gpd.GeoSeries([], crs=TARGET_CRS),
            },
            crs=TARGET_CRS,
        )
    else:
        gdf = gpd.GeoDataFrame(rows, crs=TARGET_CRS, geometry="geometry")

        # Sample DSM at each point using the containing pixel
        coords = [(p.x, p.y) for p in gdf.geometry]
        with rasterio.open(INPUT_PATHS["dsm_nj"]) as src:
            nodata = src.nodata
            samples = list(src.sample(coords, indexes=[1], masked=True))

        heights = []
        for s in samples:
            if s.mask[0] or not np.isfinite(s[0]):
                heights.append(None)
            else:
                h = float(s[0])
                if nodata is not None and np.isclose(h, nodata):
                    heights.append(None)
                else:
                    heights.append(h)

        gdf["height_m"] = heights

        # Compute height differences within each part
        gdf = gdf.sort_values(
            ["source_id", "part_id", "chainage_m"]
        ).reset_index(drop=True)

        deltas = []
        prev_key = None
        prev_h = None
        for _, r in gdf.iterrows():
            key = (r["source_id"], r["part_id"])
            h = r["height_m"]
            if key != prev_key or h is None or prev_h is None:
                deltas.append(None)
            else:
                deltas.append(h - prev_h)
            prev_key = key
            prev_h = h

        gdf["delta_height_m"] = deltas

        gdf = gdf[
            [
                "source_id",
                "part_id",
                "chainage_m",
                "height_m",
                "delta_height_m",
                "geometry",
            ]
        ]
        gdf["source_id"] = gdf["source_id"].astype(int)
        gdf["part_id"] = gdf["part_id"].astype(int)

    gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="sample_points")


if __name__ == "__main__":
    main()