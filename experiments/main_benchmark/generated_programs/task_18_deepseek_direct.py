import os
import math
import bisect
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString, Point, MultiLineString, GeometryCollection
from shapely.ops import unary_union
import rasterio

BUS_PATH = "inputs/resource_000.gpkg"
AOI_PATH = "inputs/resource_001.gpkg"
IMG_MAY_PATH = "inputs/resource_002.tif"
IMG_NOV_PATH = "inputs/resource_003.tif"
MASK_PATH = "inputs/resource_004.tif"
OUT_PATH = "outputs/result.gpkg"
CRS = "EPSG:32650"
STEP = 80.0
TOL = 1e-8


def iter_line_geoms(geom):
    if geom is None or geom.is_empty:
        return
    if isinstance(geom, LineString):
        yield geom
    elif isinstance(geom, MultiLineString):
        for g in geom.geoms:
            yield from iter_line_geoms(g)
    elif isinstance(geom, GeometryCollection):
        for g in geom.geoms:
            yield from iter_line_geoms(g)


def cumulative_lengths(coords):
    cum = [0.0]
    for i in range(1, len(coords)):
        dx = coords[i][0] - coords[i - 1][0]
        dy = coords[i][1] - coords[i - 1][1]
        cum.append(cum[-1] + math.hypot(dx, dy))
    return cum


def point_at_distance(coords, cum, d):
    total = cum[-1]
    if d <= 0.0:
        return (float(coords[0][0]), float(coords[0][1]))
    if d >= total:
        return (float(coords[-1][0]), float(coords[-1][1]))

    i = bisect.bisect_right(cum, d) - 1
    if i < 0:
        i = 0
    if i >= len(coords) - 1:
        i = len(coords) - 2

    seg_len = cum[i + 1] - cum[i]
    if seg_len <= 0.0:
        return (float(coords[i + 1][0]), float(coords[i + 1][1]))

    t = (d - cum[i]) / seg_len
    x = coords[i][0] + t * (coords[i + 1][0] - coords[i][0])
    y = coords[i][1] + t * (coords[i + 1][1] - coords[i][1])
    return (float(x), float(y))


def substring_coords(coords, cum, start, end):
    total = cum[-1]
    if start < 0.0:
        start = 0.0
    if end > total:
        end = total
    if end < start:
        start, end = end, start

    ps = point_at_distance(coords, cum, start)
    pe = point_at_distance(coords, cum, end)
    out = [ps]

    for idx, c in enumerate(coords):
        d = cum[idx]
        if d > start + TOL and d < end - TOL:
            cx, cy = float(c[0]), float(c[1])
            if math.hypot(cx - out[-1][0], cy - out[-1][1]) > TOL:
                out.append((cx, cy))

    if math.hypot(pe[0] - out[-1][0], pe[1] - out[-1][1]) > TOL:
        out.append(pe)
    else:
        out[-1] = pe

    if len(out) < 2 and math.hypot(ps[0] - pe[0], ps[1] - pe[1]) > TOL:
        out.append(pe)

    return out


def clip_line_intervals(coords, cum, zone):
    intervals = []
    if zone is None or zone.is_empty:
        return intervals

    for i in range(len(coords) - 1):
        p0 = coords[i]
        p1 = coords[i + 1]
        vx = p1[0] - p0[0]
        vy = p1[1] - p0[1]
        seg_len = math.hypot(vx, vy)
        if seg_len <= TOL:
            continue

        seg = LineString([p0, p1])
        try:
            inter = seg.intersection(zone)
        except Exception:
            continue

        seg_intervals = []
        for comp in iter_line_geoms(inter):
            ts = []
            for q in comp.coords:
                qx, qy = float(q[0]), float(q[1])
                t = ((qx - p0[0]) * vx + (qy - p0[1]) * vy) / (seg_len * seg_len)
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
                ts.append(t)

            if not ts:
                continue

            d0 = min(ts) * seg_len
            d1 = max(ts) * seg_len
            if d1 - d0 <= TOL:
                continue

            seg_intervals.append([cum[i] + d0, cum[i] + d1])

        seg_intervals.sort(key=lambda x: x[0])
        intervals.extend(seg_intervals)

    return intervals


def merge_intervals(intervals):
    if not intervals:
        return []

    intervals = sorted(intervals, key=lambda x: x[0])
    merged = []
    for a, b in intervals:
        if a > b:
            a, b = b, a
        if not merged:
            merged.append([a, b])
        elif a <= merged[-1][1] + TOL:
            if b > merged[-1][1]:
                merged[-1][1] = b
        else:
            merged.append([a, b])
    return merged


def sample_distances(length, step):
    if length <= 0.0:
        return [0.0]

    n = int(np.floor(length / step + 1e-12))
    ds = [i * step for i in range(n + 1)]

    if ds and ds[-1] > length + TOL:
        ds = ds[:-1]

    if not ds:
        ds = [0.0]

    if ds[-1] < length - TOL:
        ds.append(length)
    else:
        ds[-1] = length

    if ds[0] != 0.0:
        ds.insert(0, 0.0)

    return ds


def find_band_index(ds, name):
    target = name.upper()
    descriptions = ds.descriptions
    if descriptions is not None:
        for i, desc in enumerate(descriptions, start=1):
            if desc is not None and desc.strip().upper() == target:
                return i

    for i in range(1, ds.count + 1):
        tags = ds.tags(i)
        for value in tags.values():
            if str(value).strip().upper() == target:
                return i

    fallback = {"B3": 1, "B4": 2, "B8": 3}
    if target in fallback and fallback[target] <= ds.count:
        return fallback[target]

    raise ValueError("Band not found: " + name)


def load_ndvi_raster(path):
    with rasterio.open(path) as ds:
        b4_idx = find_band_index(ds, "B4")
        b8_idx = find_band_index(ds, "B8")

        b4 = ds.read(b4_idx).astype(np.float64)
        b8 = ds.read(b8_idx).astype(np.float64)
        m4 = ds.read_masks(b4_idx)
        m8 = ds.read_masks(b8_idx)
        transform = ds.transform

        valid = (m4 > 0) & (m8 > 0) & np.isfinite(b4) & np.isfinite(b8)
        denom = b8 + b4
        valid &= np.abs(denom) > 1e-6

        ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
        ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
        return ndvi, transform


def load_mask_allowed(path):
    with rasterio.open(path) as ds:
        idx = 1
        descriptions = ds.descriptions
        if descriptions is not None:
            for i, desc in enumerate(descriptions, start=1):
                if desc is not None and "both_dates_valid" in desc.strip().lower():
                    idx = i
                    break

        arr = ds.read(idx)
        mask = ds.read_masks(idx)
        allowed = (mask > 0) & (arr == 1)
        return allowed, ds.transform


def sample_array(arr, transform, xs, ys):
    n = len(xs)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return out

    inv = ~transform
    xs_arr = np.asarray(xs, dtype=np.float64)
    ys_arr = np.asarray(ys, dtype=np.float64)
    cols_f, rows_f = inv * (xs_arr, ys_arr)

    cols = np.floor(cols_f).astype(np.int64)
    rows = np.floor(rows_f).astype(np.int64)
    h, w = arr.shape
    inside = (cols >= 0) & (cols < w) & (rows >= 0) & (rows < h)

    if np.any(inside):
        out[inside] = arr[rows[inside], cols[inside]]
    return out


def sample_bool_array(arr, transform, xs, ys):
    n = len(xs)
    out = np.zeros(n, dtype=bool)
    if n == 0:
        return out

    inv = ~transform
    xs_arr = np.asarray(xs, dtype=np.float64)
    ys_arr = np.asarray(ys, dtype=np.float64)
    cols_f, rows_f = inv * (xs_arr, ys_arr)

    cols = np.floor(cols_f).astype(np.int64)
    rows = np.floor(rows_f).astype(np.int64)
    h, w = arr.shape
    inside = (cols >= 0) & (cols < w) & (rows >= 0) & (rows < h)

    if np.any(inside):
        out[inside] = arr[rows[inside], cols[inside]]
    return out


def write_output(records):
    out_dir = os.path.dirname(OUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    columns = [
        "source_id",
        "part_id",
        "chainage_m",
        "ndvi_may",
        "ndvi_nov",
        "delta_ndvi",
        "geometry",
    ]

    if records:
        gdf = gpd.GeoDataFrame(records, columns=columns, geometry="geometry", crs=CRS)
        gdf["source_id"] = gdf["source_id"].astype("int64")
        gdf["part_id"] = gdf["part_id"].astype("int64")
        for col in ["chainage_m", "ndvi_may", "ndvi_nov", "delta_ndvi"]:
            gdf[col] = pd.to_numeric(gdf[col], errors="coerce").astype("float64")
        gdf = gdf.sort_values(
            ["source_id", "part_id", "chainage_m"], kind="mergesort"
        ).reset_index(drop=True)
        gdf = gpd.GeoDataFrame(gdf, geometry="geometry", crs=CRS)
    else:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype="int64"),
                "part_id": pd.Series([], dtype="int64"),
                "chainage_m": pd.Series([], dtype="float64"),
                "ndvi_may": pd.Series([], dtype="float64"),
                "ndvi_nov": pd.Series([], dtype="float64"),
                "delta_ndvi": pd.Series([], dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs=CRS),
        )
        gdf = gdf.set_crs(CRS, allow_override=True)

    gdf.to_file(OUT_PATH, driver="GPKG", layer="result", index=False, engine="pyogrio")


def main():
    routes = gpd.read_file(BUS_PATH)
    aoi = gpd.read_file(AOI_PATH)

    if routes.empty or aoi.empty:
        write_output([])
        return

    routes = routes.to_crs(CRS)
    aoi = aoi.to_crs(CRS)

    aoi_geoms = [g for g in aoi.geometry if g is not None and not g.is_empty]
    if not aoi_geoms:
        write_output([])
        return

    zone = unary_union(aoi_geoms)

    if "source_id" in routes.columns:
        raw_ids = routes["source_id"].tolist()
    else:
        raw_ids = list(range(len(routes)))

    all_parts = []

    for row_pos, geom in enumerate(routes.geometry):
        try:
            source_id = int(raw_ids[row_pos])
        except Exception:
            source_id = row_pos

        source_parts = []

        for orig_part_idx, line in enumerate(iter_line_geoms(geom)):
            coords = [(float(c[0]), float(c[1])) for c in line.coords]
            if len(coords) < 2:
                continue

            cum = cumulative_lengths(coords)
            if cum[-1] <= TOL:
                continue

            intervals = clip_line_intervals(coords, cum, zone)
            intervals = merge_intervals(intervals)

            for start, end in intervals:
                if end - start <= TOL:
                    continue

                sub_coords = substring_coords(coords, cum, start, end)
                if len(sub_coords) < 2:
                    continue

                sub_geom = LineString(sub_coords)
                if sub_geom.length <= TOL:
                    continue

                sub_cum = cumulative_lengths(sub_coords)
                source_parts.append(
                    {
                        "source_id": source_id,
                        "geom": sub_geom,
                        "coords": sub_coords,
                        "cum": sub_cum,
                        "length": sub_cum[-1],
                        "orig_part_idx": orig_part_idx,
                        "orig_start": float(start),
                    }
                )

        if source_parts:
            source_parts.sort(
                key=lambda p: (
                    p["geom"].coords[0][0],
                    p["geom"].coords[0][1],
                    p["geom"].coords[-1][0],
                    p["geom"].coords[-1][1],
                    p["orig_part_idx"],
                    p["orig_start"],
                )
            )
            for part_id, part in enumerate(source_parts):
                part["part_id"] = part_id
            all_parts.extend(source_parts)

    if not all_parts:
        write_output([])
        return

    xs = []
    ys = []
    meta = []

    for part in all_parts:
        distances = sample_distances(part["length"], STEP)
        for d in distances:
            x, y = point_at_distance(part["coords"], part["cum"], d)
            xs.append(x)
            ys.append(y)
            meta.append((part["source_id"], part["part_id"], float(d)))

    ndvi_may, transform_may = load_ndvi_raster(IMG_MAY_PATH)
    ndvi_nov, transform_nov = load_ndvi_raster(IMG_NOV_PATH)
    mask_allowed, transform_mask = load_mask_allowed(MASK_PATH)

    may_values = sample_array(ndvi_may, transform_may, xs, ys)
    nov_values = sample_array(ndvi_nov, transform_nov, xs, ys)
    allowed_values = sample_bool_array(mask_allowed, transform_mask, xs, ys)

    delta_values = np.full(len(xs), np.nan, dtype=np.float64)
    valid_delta = (
        np.isfinite(may_values)
        & np.isfinite(nov_values)
        & allowed_values
    )
    delta_values[valid_delta] = nov_values[valid_delta] - may_values[valid_delta]

    records = []
    for i in range(len(xs)):
        records.append(
            {
                "source_id": int(meta[i][0]),
                "part_id": int(meta[i][1]),
                "chainage_m": float(meta[i][2]),
                "ndvi_may": None if not np.isfinite(may_values[i]) else float(may_values[i]),
                "ndvi_nov": None if not np.isfinite(nov_values[i]) else float(nov_values[i]),
                "delta_ndvi": None if not np.isfinite(delta_values[i]) else float(delta_values[i]),
                "geometry": Point(float(xs[i]), float(ys[i])),
            }
        )

    write_output(records)


if __name__ == "__main__":
    main()