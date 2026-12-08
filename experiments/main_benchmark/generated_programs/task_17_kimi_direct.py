#!/usr/bin/env python3
import os

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import Point, MultiLineString, MultiPoint, GeometryCollection
from shapely.ops import unary_union

INPUT_BUS = "inputs/resource_000.gpkg"
INPUT_METRO = "inputs/resource_001.gpkg"
INPUT_AOI = "inputs/resource_002.gpkg"
INPUT_DSM = "inputs/resource_003.tif"
OUTPUT = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
SAMPLE_DISTANCE = 50.0
BUFFER_DISTANCE = 400.0


def get_in_zone_intervals(line, zone):
    """Return maximal contiguous along-line intervals [start_m, end_m] inside zone."""
    if line.is_empty or line.length == 0:
        return []

    boundary = zone.boundary
    inter = line.intersection(boundary)

    pts = []
    if inter.is_empty:
        pass
    elif inter.geom_type == "Point":
        pts = [inter]
    elif inter.geom_type == "MultiPoint":
        pts = list(inter.geoms)
    elif inter.geom_type == "GeometryCollection":
        for g in inter.geoms:
            if g.geom_type == "Point":
                pts.append(g)
            elif g.geom_type == "MultiPoint":
                pts.extend(list(g.geoms))
    elif inter.geom_type == "LineString":
        pts.extend([Point(inter.coords[0]), Point(inter.coords[-1])])
    elif inter.geom_type == "MultiLineString":
        for seg in inter.geoms:
            pts.extend([Point(seg.coords[0]), Point(seg.coords[-1])])

    chainages = [0.0, float(line.length)]
    for p in pts:
        m = line.project(p)
        m = max(0.0, min(float(line.length), m))
        if 0.0 < m < float(line.length):
            chainages.append(m)

    chainages = sorted(set(chainages))
    deduped = []
    for m in chainages:
        if not deduped or abs(m - deduped[-1]) > 1e-6:
            deduped.append(m)
    chainages = deduped

    intervals = []
    for i in range(len(chainages) - 1):
        s, e = chainages[i], chainages[i + 1]
        if e - s < 1e-6:
            continue
        mid = (s + e) / 2.0
        mid_pt = line.interpolate(mid)
        if zone.covers(mid_pt):
            intervals.append((s, e))

    if not intervals:
        return []

    merged = [list(intervals[0])]
    for s, e in intervals[1:]:
        if abs(s - merged[-1][1]) < 1e-6:
            merged[-1][1] = e
        else:
            merged.append([s, e])

    return [(float(s), float(e)) for s, e in merged]


def sample_interval(line, start_m, end_m, distance):
    """Sample every distance along [start_m, end_m]; always include endpoints without duplication."""
    samples = []
    if end_m <= start_m:
        return samples

    samples.append((start_m, line.interpolate(start_m)))

    d = distance
    while d < end_m - 1e-9:
        samples.append((d, line.interpolate(d)))
        d += distance

    if abs(samples[-1][0] - end_m) > 1e-9:
        samples.append((end_m, line.interpolate(end_m)))

    return samples


def oriented_endpoint_key(start_pt, end_pt):
    return (start_pt.x, start_pt.y, end_pt.x, end_pt.y)


def main():
    bus = gpd.read_file(INPUT_BUS)
    metro = gpd.read_file(INPUT_METRO)
    aoi = gpd.read_file(INPUT_AOI)
    dsm = rasterio.open(INPUT_DSM)

    aoi_t = aoi.to_crs(TARGET_CRS)
    metro_t = metro.to_crs(TARGET_CRS)
    bus_t = bus.to_crs(TARGET_CRS)

    aoi_union = aoi_t.unary_union

    metro_in_aoi = metro_t[metro_t.geometry.within(aoi_union)].copy()

    if len(metro_in_aoi) == 0:
        region = unary_union([])
    else:
        buffers = metro_in_aoi.geometry.buffer(BUFFER_DISTANCE)
        region = unary_union(buffers).intersection(aoi_union)

    bus_t = bus_t.reset_index(drop=True)
    bus_t["source_id"] = bus_t.index.astype(np.int64)

    records = []

    for _, row in bus_t.iterrows():
        source_id = int(row["source_id"])
        geom = row.geometry

        lines = []
        if geom.geom_type == "LineString":
            lines = [geom]
        elif geom.geom_type == "MultiLineString":
            lines = list(geom.geoms)
        else:
            continue

        parts_info = []
        for line_idx, line in enumerate(lines):
            intervals = get_in_zone_intervals(line, region)
            for s, e in intervals:
                start_pt = line.interpolate(s)
                end_pt = line.interpolate(e)
                parts_info.append((start_pt, end_pt, s, e, line_idx, line))

        parts_info.sort(key=lambda x: (oriented_endpoint_key(x[0], x[1]), x[4], x[2]))

        for part_id, (start_pt, end_pt, s, e, line_idx, line) in enumerate(parts_info):
            samples = sample_interval(line, s, e, SAMPLE_DISTANCE)
            for chainage_m, pt in samples:
                records.append({
                    "source_id": source_id,
                    "part_id": part_id,
                    "chainage_m": chainage_m - s,
                    "geometry": pt,
                })

    if records:
        gdf = gpd.GeoDataFrame(records, crs=TARGET_CRS)
    else:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype=np.int64),
                "part_id": pd.Series(dtype=np.int64),
                "chainage_m": pd.Series(dtype=np.float64),
                "height_m": pd.Series(dtype=np.float64),
                "delta_height_m": pd.Series(dtype=np.float64),
                "geometry": gpd.GeoSeries([], dtype="geometry", crs=TARGET_CRS),
            },
            crs=TARGET_CRS,
        )
        gdf = gdf.set_geometry("geometry")

    if len(gdf) > 0:
        coords = [(p.x, p.y) for p in gdf.geometry]
        dsm_values = list(dsm.sample(coords))

        heights = []
        nodata = dsm.nodata
        for v in dsm_values:
            if len(v) == 0:
                heights.append(None)
            else:
                h = float(v[0])
                if nodata is not None and abs(h - nodata) < 1e-6:
                    heights.append(None)
                elif not np.isfinite(h):
                    heights.append(None)
                else:
                    heights.append(h)

        gdf["height_m"] = heights

        gdf = gdf.sort_values(["source_id", "part_id", "chainage_m"]).reset_index(drop=True)
        gdf["delta_height_m"] = gdf.groupby(["source_id", "part_id"])["height_m"].diff()
    else:
        gdf["height_m"] = pd.Series(dtype=np.float64)
        gdf["delta_height_m"] = pd.Series(dtype=np.float64)

    gdf = gdf[["source_id", "part_id", "chainage_m", "height_m", "delta_height_m", "geometry"]]

    gdf["source_id"] = gdf["source_id"].astype(np.int64)
    gdf["part_id"] = gdf["part_id"].astype(np.int64)
    gdf["chainage_m"] = gdf["chainage_m"].astype(np.float64)
    gdf["height_m"] = pd.to_numeric(gdf["height_m"], errors="coerce")
    gdf["delta_height_m"] = pd.to_numeric(gdf["delta_height_m"], errors="coerce")

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)
    gdf.to_file(OUTPUT, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()