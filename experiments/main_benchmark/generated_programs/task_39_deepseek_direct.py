import os
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import LineString, Point, GeometryCollection, MultiLineString, LinearRing
from shapely.ops import unary_union

TARGET_CRS = "EPSG:32650"
DISTANCE_M = 30.0
EPS_LEN = 1e-9
EPS_T = 1e-12
EPS_COORD = 1e-7


def clean_coords(coords):
    out = []
    for c in coords:
        x = float(c[0])
        y = float(c[1])
        if not out or math.hypot(x - out[-1][0], y - out[-1][1]) > EPS_LEN:
            out.append((x, y))
    return out


def iter_original_line_parts(geom):
    if geom is None or geom.is_empty:
        return
    gt = geom.geom_type
    if gt == "LineString":
        yield geom
    elif gt == "MultiLineString":
        for g in geom.geoms:
            yield from iter_original_line_parts(g)
    elif gt == "GeometryCollection":
        for g in geom.geoms:
            yield from iter_original_line_parts(g)
    elif gt == "LinearRing":
        yield LineString(list(geom.coords))


def iter_line_parts(geom):
    if geom is None or geom.is_empty:
        return
    gt = geom.geom_type
    if gt == "LineString":
        yield geom
    elif gt in ("MultiLineString", "GeometryCollection"):
        for g in geom.geoms:
            yield from iter_line_parts(g)
    elif gt == "LinearRing":
        yield LineString(list(geom.coords))


def interpolate_coord(p0, p1, t):
    if t <= EPS_T:
        return (p0[0], p0[1])
    if t >= 1.0 - EPS_T:
        return (p1[0], p1[1])
    return (
        p0[0] + t * (p1[0] - p0[0]),
        p0[1] + t * (p1[1] - p0[1]),
    )


def segment_intervals(p0, p1, zones):
    if zones is None or zones.is_empty:
        return []

    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    seg_len2 = dx * dx + dy * dy
    if seg_len2 <= EPS_LEN * EPS_LEN:
        return []

    seg_len = math.sqrt(seg_len2)
    seg = LineString([p0, p1])

    try:
        inter = seg.intersection(zones)
    except Exception:
        return []

    ranges = []
    for part in iter_line_parts(inter):
        coords = list(part.coords)
        if len(coords) < 2:
            continue

        ts = []
        for c in coords:
            t = ((c[0] - p0[0]) * dx + (c[1] - p0[1]) * dy) / seg_len2
            ts.append(t)

        if not ts:
            continue

        t0 = min(ts)
        t1 = max(ts)
        t0 = max(0.0, min(1.0, t0))
        t1 = max(0.0, min(1.0, t1))

        if t1 - t0 > EPS_T:
            ranges.append((t0, t1))

    if not ranges:
        return []

    ranges.sort(key=lambda r: (r[0], r[1]))
    merged = []
    for t0, t1 in ranges:
        if not merged:
            merged.append([t0, t1])
        else:
            last = merged[-1]
            if t0 <= last[1] + 1e-9:
                if t1 > last[1]:
                    last[1] = t1
            else:
                merged.append([t0, t1])

    out = []
    for t0, t1 in merged:
        if (t1 - t0) * seg_len > EPS_LEN:
            out.append((t0, t1))
    return out


def append_traversal(traversals, active_coords, source_id, orig_part_order, start_orig):
    if active_coords is None or len(active_coords) < 2:
        return
    line = LineString(active_coords)
    if line.length <= EPS_LEN:
        return
    traversals.append(
        {
            "source_id": int(source_id),
            "orig_part_order": int(orig_part_order),
            "start_original_chainage": float(start_orig),
            "line": line,
        }
    )


def clip_original_part(coords, zones, source_id, orig_part_order):
    coords = clean_coords(coords)
    if len(coords) < 2:
        return []

    cumulative = [0.0]
    for i in range(1, len(coords)):
        cumulative.append(
            cumulative[-1]
            + math.hypot(
                coords[i][0] - coords[i - 1][0],
                coords[i][1] - coords[i - 1][1],
            )
        )

    traversals = []
    active_coords = None
    active_start_orig = None
    active_last_seg = None
    active_last_t1 = None
    active_end_pt = None

    for seg_idx in range(len(coords) - 1):
        p0 = coords[seg_idx]
        p1 = coords[seg_idx + 1]
        seg_len = cumulative[seg_idx + 1] - cumulative[seg_idx]
        if seg_len <= EPS_LEN:
            continue

        intervals = segment_intervals(p0, p1, zones)
        for t0, t1 in intervals:
            if t1 - t0 <= EPS_T:
                continue

            q0 = interpolate_coord(p0, p1, t0)
            q1 = interpolate_coord(p0, p1, t1)
            if math.hypot(q1[0] - q0[0], q1[1] - q0[1]) <= EPS_LEN:
                continue

            start_orig = cumulative[seg_idx] + t0 * seg_len

            contiguous = False
            if active_coords is not None:
                if (
                    active_last_seg is not None
                    and active_last_seg + 1 == seg_idx
                    and active_last_t1 >= 1.0 - 1e-9
                    and t0 <= 1e-9
                    and active_end_pt is not None
                    and math.hypot(
                        active_end_pt[0] - q0[0],
                        active_end_pt[1] - q0[1],
                    )
                    <= EPS_COORD
                ):
                    contiguous = True

            if contiguous:
                if (
                    math.hypot(
                        active_coords[-1][0] - q1[0],
                        active_coords[-1][1] - q1[1],
                    )
                    > EPS_LEN
                ):
                    active_coords.append(q1)
                active_last_seg = seg_idx
                active_last_t1 = t1
                active_end_pt = q1
            else:
                if active_coords is not None:
                    append_traversal(
                        traversals,
                        active_coords,
                        source_id,
                        orig_part_order,
                        active_start_orig,
                    )
                active_coords = [q0, q1]
                active_start_orig = start_orig
                active_last_seg = seg_idx
                active_last_t1 = t1
                active_end_pt = q1

    if active_coords is not None:
        append_traversal(
            traversals,
            active_coords,
            source_id,
            orig_part_order,
            active_start_orig,
        )

    return traversals


def sample_dsm(x, y, dsm_arr, dsm_transform, dsm_width, dsm_height):
    col_f, row_f = ~dsm_transform * (x, y)
    col = int(math.floor(col_f))
    row = int(math.floor(row_f))

    if col < 0 or row < 0 or col >= dsm_width or row >= dsm_height:
        return None

    val = dsm_arr[row, col]
    if np.ma.is_masked(val):
        return None

    try:
        fval = float(val)
    except Exception:
        return None

    if not math.isfinite(fval):
        return None

    return fval


def make_samples_for_part(
    part,
    part_id,
    dsm_arr,
    dsm_transform,
    dsm_width,
    dsm_height,
):
    line = part["line"]
    length = line.length
    if length <= EPS_LEN:
        return []

    distances = [0.0]
    d = DISTANCE_M
    while d < length - 1e-12:
        distances.append(float(d))
        d += DISTANCE_M

    if length - distances[-1] > 1e-12:
        distances.append(float(length))

    samples = []
    previous_height = None

    for idx, d in enumerate(distances):
        if d <= 0.0:
            pt = Point(line.coords[0][0], line.coords[0][1])
        elif d >= length - 1e-12:
            d = length
            pt = Point(line.coords[-1][0], line.coords[-1][1])
        else:
            pt = line.interpolate(d)

        height = sample_dsm(
            pt.x,
            pt.y,
            dsm_arr,
            dsm_transform,
            dsm_width,
            dsm_height,
        )

        if idx == 0 or height is None or previous_height is None:
            delta_height = None
        else:
            delta_height = float(height - previous_height)

        samples.append(
            {
                "source_id": int(part["source_id"]),
                "part_id": int(part_id),
                "chainage_m": float(d),
                "height_m": None if height is None else float(height),
                "delta_height_m": (
                    None if delta_height is None else float(delta_height)
                ),
                "geometry": pt,
            }
        )

        previous_height = height

    return samples


def part_sort_key(part):
    line = part["line"]
    c0 = line.coords[0]
    c1 = line.coords[-1]
    return (
        float(c0[0]),
        float(c0[1]),
        float(c1[0]),
        float(c1[1]),
        int(part["orig_part_order"]),
        float(part["start_original_chainage"]),
    )


def main():
    routes = gpd.read_file("inputs/resource_000.gpkg")
    aoi = gpd.read_file("inputs/resource_002.gpkg")

    routes = routes.reset_index(drop=True)
    routes_32650 = routes.to_crs(TARGET_CRS)
    aoi_32650 = aoi.to_crs(TARGET_CRS)

    aoi_union = unary_union(list(aoi_32650.geometry))
    if aoi_union is not None and not aoi_union.is_empty and not aoi_union.is_valid:
        aoi_union = aoi_union.buffer(0)

    with rasterio.open("inputs/resource_001.tif") as dsm:
        dsm_arr = dsm.read(1, masked=True)
        dsm_transform = dsm.transform
        dsm_width = dsm.width
        dsm_height = dsm.height

    all_parts = []
    orig_part_order = 0

    for source_id, geom in enumerate(routes_32650.geometry):
        for original_part in iter_original_line_parts(geom):
            coords = [(float(c[0]), float(c[1])) for c in original_part.coords]
            parts = clip_original_part(
                coords,
                aoi_union,
                source_id,
                orig_part_order,
            )
            all_parts.extend(parts)
            orig_part_order += 1

    all_parts.sort(key=part_sort_key)

    records = []
    for part_id, part in enumerate(all_parts):
        records.extend(
            make_samples_for_part(
                part,
                part_id,
                dsm_arr,
                dsm_transform,
                dsm_width,
                dsm_height,
            )
        )

    if records:
        gdf = gpd.GeoDataFrame(records, geometry="geometry", crs=TARGET_CRS)
        gdf["source_id"] = gdf["source_id"].astype("int64")
        gdf["part_id"] = gdf["part_id"].astype("int64")
        gdf["chainage_m"] = gdf["chainage_m"].astype("float64")
        gdf["height_m"] = pd.to_numeric(
            gdf["height_m"], errors="coerce"
        ).astype("float64")
        gdf["delta_height_m"] = pd.to_numeric(
            gdf["delta_height_m"], errors="coerce"
        ).astype("float64")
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
    else:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "height_m": pd.Series(dtype="float64"),
                "delta_height_m": pd.Series(dtype="float64"),
                "geometry": gpd.GeoSeries([], crs=TARGET_CRS),
            },
            geometry="geometry",
            crs=TARGET_CRS,
        )

    out_path = "outputs/result.gpkg"
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    gdf.to_file(
        out_path,
        layer="result",
        driver="GPKG",
        index=False,
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()