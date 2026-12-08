import os
import math

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import (
    LineString,
    MultiLineString,
    GeometryCollection,
    LinearRing,
    Point,
)
from shapely.ops import unary_union


TARGET_CRS = "EPSG:32650"
SAMPLE_DISTANCE = 50.0
BUFFER_DISTANCE = 400.0


def _get_line_geoms(geom):
    """Extract LineString components from a shapely geometry."""
    out = []
    if geom is None or geom.is_empty:
        return out

    gt = geom.geom_type
    if gt in ("LineString", "LinearRing"):
        coords = [(float(c[0]), float(c[1])) for c in geom.coords]
        if len(coords) >= 2:
            out.append(LineString(coords))
    elif gt in ("MultiLineString", "GeometryCollection"):
        for sub in geom.geoms:
            out.extend(_get_line_geoms(sub))
    return out


def _same_xy(a, b, tol=1e-7):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def _inside_pieces_ordered(segment, region):
    """Return ordered linear pieces of segment inside region."""
    if region is None or region.is_empty:
        return []

    inter = segment.intersection(region)
    line_geoms = _get_line_geoms(inter)
    if not line_geoms:
        return []

    p0 = segment.coords[0]
    p1 = segment.coords[-1]
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    den = dx * dx + dy * dy
    if den <= 0.0:
        return []

    pieces = []
    for g in line_geoms:
        coords = [(float(c[0]), float(c[1])) for c in g.coords]
        if len(coords) < 2:
            continue

        t_first = ((coords[0][0] - p0[0]) * dx + (coords[0][1] - p0[1]) * dy) / den
        t_last = ((coords[-1][0] - p0[0]) * dx + (coords[-1][1] - p0[1]) * dy) / den

        if t_first > t_last:
            coords = coords[::-1]
            t_first, t_last = t_last, t_first

        if len(coords) >= 2:
            pieces.append((t_first, t_last, coords))

    pieces.sort(key=lambda x: x[0])
    return pieces


def extract_original_line_parts(geom):
    """Return (original_part_index, LineString) pairs in original geometry order."""
    if geom is None or geom.is_empty:
        return []

    gt = geom.geom_type
    if gt == "LineString":
        return [(0, geom)]
    if gt == "MultiLineString":
        return [(i, part) for i, part in enumerate(geom.geoms)]
    if gt == "GeometryCollection":
        parts = []
        idx = 0
        for sub in geom.geoms:
            sub_parts = extract_original_line_parts(sub)
            for _, part in sub_parts:
                parts.append((idx, part))
                idx += 1
        return parts
    return []


def clip_line_to_region(line, region, original_part_index=0):
    """
    Clip a line to region, preserving original coordinate direction and traversal order.
    Split only when the line leaves and later re-enters region.
    """
    if region is None or region.is_empty:
        return []

    coords = [(float(c[0]), float(c[1])) for c in line.coords]
    if len(coords) < 2:
        return []

    parts = []
    current_coords = []
    current_start_chainage = 0.0
    cumulative = 0.0

    def finish_current():
        nonlocal current_coords, current_start_chainage
        if len(current_coords) >= 2:
            clipped = LineString(current_coords)
            if clipped.length > 0.0:
                parts.append(
                    {
                        "geom": clipped,
                        "orig_part_index": int(original_part_index),
                        "start_chainage": float(current_start_chainage),
                    }
                )
        current_coords = []
        current_start_chainage = 0.0

    for i in range(len(coords) - 1):
        p0 = coords[i]
        p1 = coords[i + 1]
        segment_length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])

        if segment_length <= 0.0:
            continue

        segment = LineString([p0, p1])
        pieces = _inside_pieces_ordered(segment, region)

        if not pieces:
            finish_current()
        else:
            for j, (t0, _t1, piece_coords) in enumerate(pieces):
                piece_coords = [(float(c[0]), float(c[1])) for c in piece_coords]
                if len(piece_coords) < 2:
                    continue

                start_pt = piece_coords[0]
                if current_coords:
                    if not _same_xy(current_coords[-1], start_pt):
                        finish_current()

                if not current_coords:
                    current_start_chainage = cumulative + t0 * segment_length
                    current_coords = list(piece_coords)
                else:
                    current_coords.extend(piece_coords[1:])

                end_pt = piece_coords[-1]

                if j < len(pieces) - 1:
                    next_start = pieces[j + 1][2][0]
                    if not _same_xy(end_pt, next_start):
                        finish_current()
                else:
                    if not _same_xy(end_pt, p1):
                        finish_current()

        cumulative += segment_length

    finish_current()
    return parts


def _sample_distances(length, spacing):
    if length <= 0.0:
        return []

    dists = [0.0]
    d = float(spacing)
    tol = 1e-7

    while d < length - tol:
        dists.append(float(d))
        d += spacing

    if abs(dists[-1] - length) > tol:
        dists.append(float(length))

    return dists


def _raster_value(data, inv_transform, width, height, x, y, nodata):
    col_f, row_f = inv_transform * (x, y)
    col = int(math.floor(col_f))
    row = int(math.floor(row_f))

    if col < 0 or col >= width or row < 0 or row >= height:
        return None

    val = data[row, col]
    if np.ma.is_masked(val):
        return None

    v = float(val)
    if not np.isfinite(v):
        return None

    if nodata is not None:
        try:
            nd = float(nodata)
            if np.isfinite(nd) and abs(v - nd) <= 1e-12:
                return None
        except Exception:
            pass

    return v


def main():
    bus_path = "inputs/resource_000.gpkg"
    metro_path = "inputs/resource_001.gpkg"
    aoi_path = "inputs/resource_002.gpkg"
    dsm_path = "inputs/resource_003.tif"
    out_path = "outputs/result.gpkg"

    bus = gpd.read_file(bus_path).to_crs(TARGET_CRS)
    metro = gpd.read_file(metro_path).to_crs(TARGET_CRS)
    aoi = gpd.read_file(aoi_path).to_crs(TARGET_CRS)

    aoi_union = aoi.geometry.unary_union

    metro_selected = metro[metro.geometry.within(aoi_union)].copy()

    if len(metro_selected) == 0:
        region = GeometryCollection()
    else:
        station_buffers = metro_selected.geometry.buffer(BUFFER_DISTANCE)
        stations_union = unary_union(list(station_buffers))
        region = stations_union.intersection(aoi_union)

    out_source = []
    out_part = []
    out_chainage = []
    out_height = []
    out_delta = []
    out_geoms = []

    with rasterio.open(dsm_path) as src:
        data = src.read(1, masked=True)
        inv_transform = ~src.transform
        width = src.width
        height = src.height
        nodata = src.nodata

        if not region.is_empty:
            for source_id, geom in enumerate(bus.geometry):
                traversals = []

                for original_part_index, original_part in extract_original_line_parts(geom):
                    traversals.extend(
                        clip_line_to_region(original_part, region, original_part_index)
                    )

                if not traversals:
                    continue

                def sort_key(tr):
                    c = list(tr["geom"].coords)
                    return (
                        float(c[0][0]),
                        float(c[0][1]),
                        float(c[-1][0]),
                        float(c[-1][1]),
                        int(tr["orig_part_index"]),
                        float(tr["start_chainage"]),
                    )

                traversals.sort(key=sort_key)

                for part_id, tr in enumerate(traversals):
                    part_geom = tr["geom"]
                    part_length = float(part_geom.length)

                    if part_length <= 0.0:
                        continue

                    distances = _sample_distances(part_length, SAMPLE_DISTANCE)
                    previous_height = None

                    for dist in distances:
                        if dist <= 1e-12:
                            point = Point(part_geom.coords[0])
                        elif abs(dist - part_length) <= 1e-9:
                            point = Point(part_geom.coords[-1])
                        else:
                            point = part_geom.interpolate(float(dist), normalized=False)

                        sampled_height = _raster_value(
                            data,
                            inv_transform,
                            width,
                            height,
                            point.x,
                            point.y,
                            nodata,
                        )

                        if previous_height is None or sampled_height is None:
                            delta_height = None
                        else:
                            delta_height = float(sampled_height - previous_height)

                        out_source.append(int(source_id))
                        out_part.append(int(part_id))
                        out_chainage.append(float(dist))
                        out_height.append(sampled_height)
                        out_delta.append(delta_height)
                        out_geoms.append(point)

                        previous_height = sampled_height

    if out_geoms:
        height_values = np.array(
            [np.nan if v is None else float(v) for v in out_height], dtype=np.float64
        )
        delta_values = np.array(
            [np.nan if v is None else float(v) for v in out_delta], dtype=np.float64
        )

        geometry = gpd.GeoSeries(out_geoms, crs=TARGET_CRS)
        result = gpd.GeoDataFrame(
            {
                "source_id": np.asarray(out_source, dtype=np.int64),
                "part_id": np.asarray(out_part, dtype=np.int64),
                "chainage_m": np.asarray(out_chainage, dtype=np.float64),
                "height_m": height_values,
                "delta_height_m": delta_values,
            },
            geometry=geometry,
            crs=TARGET_CRS,
        )
    else:
        result = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "height_m": pd.Series(dtype="float64"),
                "delta_height_m": pd.Series(dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    result.to_file(out_path, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()