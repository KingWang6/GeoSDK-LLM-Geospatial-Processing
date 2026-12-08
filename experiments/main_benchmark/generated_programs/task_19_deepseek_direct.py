import os
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from numpy.lib.stride_tricks import sliding_window_view


BUS_PATH = "inputs/resource_000.gpkg"
AOI_PATH = "inputs/resource_001.gpkg"
DSM_PATH = "inputs/resource_002.tif"
OUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
SAMPLE_DISTANCE = 90.0
FOCAL_SIZE = 7


def get_source_id(row, fallback_idx):
    if "source_id" in row.index and not pd.isna(row["source_id"]):
        try:
            return int(row["source_id"])
        except (TypeError, ValueError):
            return int(fallback_idx)
    return int(fallback_idx)


def compute_relief_raster(path):
    with rasterio.open(path) as src:
        band = src.read(1, masked=True)
        transform = src.transform
        width = src.width
        height = src.height

    if np.ma.isMaskedArray(band):
        data = band.astype(np.float64).filled(np.nan)
        valid = ~np.ma.getmaskarray(band)
    else:
        data = np.asarray(band, dtype=np.float64)
        valid = np.ones(data.shape, dtype=bool)

    valid = valid & np.isfinite(data)

    relief = np.full((height, width), np.nan, dtype=np.float64)
    if height >= FOCAL_SIZE and width >= FOCAL_SIZE:
        data_zero = np.where(valid, data, 0.0)
        win_data = sliding_window_view(data_zero, (FOCAL_SIZE, FOCAL_SIZE))
        win_valid = sliding_window_view(valid, (FOCAL_SIZE, FOCAL_SIZE)).all(axis=(-1, -2))
        win_max = win_data.max(axis=(-1, -2))
        win_min = win_data.min(axis=(-1, -2))
        inner = np.where(win_valid, win_max - win_min, np.nan)
        half = FOCAL_SIZE // 2
        relief[half:height - half, half:width - half] = inner

    return relief, transform, width, height


def collect_t_values(geom, x0, y0, dx, dy, l2, ts):
    if geom is None or geom.is_empty:
        return

    gt = geom.geom_type

    if gt == "Point":
        x, y = geom.x, geom.y
        t = ((x - x0) * dx + (y - y0) * dy) / l2
        ts.append(max(0.0, min(1.0, t)))
        return

    if gt in ("LineString", "LinearRing"):
        for coord in geom.coords:
            x, y = coord[0], coord[1]
            t = ((x - x0) * dx + (y - y0) * dy) / l2
            ts.append(max(0.0, min(1.0, t)))
        return

    if gt in ("MultiPoint", "MultiLineString", "GeometryCollection", "MultiPolygon"):
        for g in geom.geoms:
            collect_t_values(g, x0, y0, dx, dy, l2, ts)
        return

    if gt == "Polygon":
        rings = [geom.exterior] + list(geom.interiors)
        for ring in rings:
            for coord in ring.coords:
                x, y = coord[0], coord[1]
                t = ((x - x0) * dx + (y - y0) * dy) / l2
                ts.append(max(0.0, min(1.0, t)))


def segment_inside_intervals(p0, p1, zone_union, zone_boundary):
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0
    l2 = dx * dx + dy * dy

    if l2 <= 0.0:
        return []

    seg = LineString([p0, p1])

    try:
        if not seg.intersects(zone_union):
            return []
        if zone_union.covers(seg):
            return [(0.0, 1.0)]
    except Exception:
        pass

    ts = [0.0, 1.0]

    try:
        inter = seg.intersection(zone_boundary)
        collect_t_values(inter, x0, y0, dx, dy, l2, ts)
    except Exception:
        pass

    ts_sorted = []
    for t in sorted(ts):
        if not ts_sorted or abs(t - ts_sorted[-1]) > 1e-12:
            ts_sorted.append(t)

    intervals = []
    for a, b in zip(ts_sorted[:-1], ts_sorted[1:]):
        if b - a <= 1e-12:
            continue
        mt = (a + b) * 0.5
        pt = Point(x0 + dx * mt, y0 + dy * mt)
        try:
            inside = zone_union.covers(pt)
        except Exception:
            inside = zone_union.contains(pt) or zone_union.touches(pt)

        if inside:
            intervals.append((a, b))

    merged = []
    for a, b in intervals:
        if merged and a <= merged[-1][1] + 1e-12:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))

    return merged


def points_close(a, b, tol=1e-7):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def finalize_part(current):
    return {
        "source_id": current["source_id"],
        "orig_part_idx": current["orig_part_idx"],
        "orig_start_chain": current["orig_start_chain"],
        "coords": current["coords"],
        "length": current["length"],
        "start_pt": current["coords"][0],
        "end_pt": current["coords"][-1],
    }


def process_line_coords(coords, source_id, orig_part_idx, zone_union, zone_boundary, parts):
    n = len(coords)
    if n < 2:
        return

    cum = [0.0]
    for i in range(1, n):
        dx = coords[i][0] - coords[i - 1][0]
        dy = coords[i][1] - coords[i - 1][1]
        cum.append(cum[-1] + math.hypot(dx, dy))

    current = None

    for i in range(n - 1):
        p0 = (float(coords[i][0]), float(coords[i][1]))
        p1 = (float(coords[i + 1][0]), float(coords[i + 1][1]))
        seg_len = cum[i + 1] - cum[i]

        if seg_len <= 1e-12:
            continue

        intervals = segment_inside_intervals(p0, p1, zone_union, zone_boundary)

        for a, b in intervals:
            if b - a <= 1e-12:
                continue

            sx = p0[0] + (p1[0] - p0[0]) * a
            sy = p0[1] + (p1[1] - p0[1]) * a
            ex = p0[0] + (p1[0] - p0[0]) * b
            ey = p0[1] + (p1[1] - p0[1]) * b

            start_pt = (float(sx), float(sy))
            end_pt = (float(ex), float(ey))

            orig_start = cum[i] + seg_len * a
            orig_end = cum[i] + seg_len * b
            piece_len = seg_len * (b - a)

            if piece_len <= 1e-9:
                continue

            contiguous = (
                current is not None
                and abs(orig_start - current["last_orig_chain"]) <= 1e-7
                and points_close(start_pt, current["last_pt"])
            )

            if not contiguous:
                if current is not None and current["length"] > 1e-9 and len(current["coords"]) >= 2:
                    parts.append(finalize_part(current))

                current = {
                    "source_id": source_id,
                    "orig_part_idx": orig_part_idx,
                    "orig_start_chain": orig_start,
                    "coords": [start_pt],
                    "length": 0.0,
                    "last_orig_chain": orig_start,
                    "last_pt": start_pt,
                }

            if not points_close(start_pt, current["coords"][-1]):
                current["coords"].append(start_pt)

            if not points_close(end_pt, current["coords"][-1]):
                current["coords"].append(end_pt)

            current["length"] += piece_len
            current["last_orig_chain"] = orig_end
            current["last_pt"] = end_pt

    if current is not None and current["length"] > 1e-9 and len(current["coords"]) >= 2:
        parts.append(finalize_part(current))


def extract_line_parts(geom):
    if geom is None or geom.is_empty:
        return []

    gt = geom.geom_type

    if gt == "LineString":
        return [(0, list(geom.coords))]

    if gt == "MultiLineString":
        result = []
        for i, g in enumerate(geom.geoms):
            if g.geom_type == "LineString" and not g.is_empty:
                result.append((i, list(g.coords)))
        return result

    if gt in ("GeometryCollection", "MultiPolygon"):
        result = []
        idx = 0
        for g in geom.geoms:
            for _, coords in extract_line_parts(g):
                result.append((idx, coords))
                idx += 1
        return result

    return []


def sample_raster_value(x, y, relief, inv_transform, width, height):
    col_f, row_f = inv_transform * (x, y)
    col = int(math.floor(col_f))
    row = int(math.floor(row_f))

    if col < 0 or col >= width or row < 0 or row >= height:
        return np.nan

    value = relief[row, col]
    if not np.isfinite(value):
        return np.nan
    return float(value)


def main():
    relief, transform, raster_width, raster_height = compute_relief_raster(DSM_PATH)
    inv_transform = ~transform

    routes = gpd.read_file(BUS_PATH)
    aoi = gpd.read_file(AOI_PATH)

    routes = routes.to_crs(TARGET_CRS)
    aoi = aoi.to_crs(TARGET_CRS)

    if len(aoi) == 0:
        zone_union = None
        zone_boundary = None
    else:
        zone_union = unary_union(list(aoi.geometry))
        if zone_union is None or zone_union.is_empty:
            zone_union = None
            zone_boundary = None
        else:
            zone_boundary = zone_union.boundary

    parts = []

    if zone_union is not None:
        for idx, row in routes.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            source_id = get_source_id(row, idx)

            for orig_part_idx, coords in extract_line_parts(geom):
                process_line_coords(
                    coords,
                    source_id,
                    orig_part_idx,
                    zone_union,
                    zone_boundary,
                    parts,
                )

    parts.sort(
        key=lambda p: (
            p["start_pt"][0],
            p["start_pt"][1],
            p["end_pt"][0],
            p["end_pt"][1],
            p["source_id"],
            p["orig_part_idx"],
            p["orig_start_chain"],
        )
    )

    records = []

    for part_id, part in enumerate(parts):
        part_line = LineString(part["coords"])
        total_length = part_line.length

        if total_length <= 1e-9:
            continue

        n_full = int(math.floor(total_length / SAMPLE_DISTANCE + 1e-12))
        distances = []

        for k in range(n_full + 1):
            d = k * SAMPLE_DISTANCE
            if d > total_length + 1e-9:
                break
            distances.append(min(d, total_length))

        if not distances or distances[0] > 1e-9:
            distances.insert(0, 0.0)

        if abs(distances[-1] - total_length) > 1e-9:
            distances.append(total_length)

        prev_relief = None

        for chainage in distances:
            pt = part_line.interpolate(chainage)
            relief_value = sample_raster_value(
                pt.x,
                pt.y,
                relief,
                inv_transform,
                raster_width,
                raster_height,
            )

            if (
                prev_relief is None
                or not np.isfinite(prev_relief)
                or not np.isfinite(relief_value)
            ):
                delta_value = np.nan
            else:
                delta_value = relief_value - prev_relief

            records.append(
                {
                    "source_id": int(part["source_id"]),
                    "part_id": int(part_id),
                    "chainage_m": float(chainage),
                    "relief_7_m": float(relief_value) if np.isfinite(relief_value) else np.nan,
                    "delta_relief_7_m": float(delta_value) if np.isfinite(delta_value) else np.nan,
                    "geometry": pt,
                }
            )

            prev_relief = relief_value

    if records:
        gdf = gpd.GeoDataFrame(records, geometry="geometry", crs=TARGET_CRS)
    else:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "relief_7_m": pd.Series(dtype="float64"),
                "delta_relief_7_m": pd.Series(dtype="float64"),
                "geometry": gpd.GeoSeries([], dtype="geometry"),
            },
            geometry="geometry",
            crs=TARGET_CRS,
        )

    gdf = gdf[
        [
            "source_id",
            "part_id",
            "chainage_m",
            "relief_7_m",
            "delta_relief_7_m",
            "geometry",
        ]
    ]

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    gdf.to_file(OUT_PATH, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()