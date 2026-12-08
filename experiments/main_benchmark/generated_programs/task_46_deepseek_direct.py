import math
import os

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import shapely
from pyproj import CRS

INPUT_VECTOR = "inputs/resource_000.gpkg"
INPUT_RASTER = "inputs/resource_001.tif"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "result"
TARGET_CRS = "EPSG:32649"


def _crs_equal(a, b):
    if a is None or b is None:
        return a is b
    try:
        return CRS.from_user_input(a) == CRS.from_user_input(b)
    except Exception:
        return str(a) == str(b)


def _safe_geom_for_predicate(geom):
    if geom is None:
        return None
    try:
        if geom.is_empty:
            return None
        if geom.is_valid:
            return geom
    except Exception:
        return None
    try:
        if hasattr(shapely, "make_valid"):
            return shapely.make_valid(geom)
    except Exception:
        pass
    try:
        return geom.buffer(0)
    except Exception:
        return geom


def _intersects_or_on_boundary(geom, xs, ys):
    xs = np.asarray(xs, dtype=float).ravel()
    ys = np.asarray(ys, dtype=float).ravel()
    if xs.size == 0:
        return np.zeros(0, dtype=bool)

    test_geom = _safe_geom_for_predicate(geom)
    if test_geom is None or test_geom.is_empty:
        return np.zeros(xs.shape, dtype=bool)

    if hasattr(shapely, "intersects_xy"):
        try:
            return np.asarray(shapely.intersects_xy(test_geom, xs, ys), dtype=bool)
        except Exception:
            pass

    if hasattr(shapely, "points"):
        try:
            pts = shapely.points(xs, ys)
            return np.asarray(shapely.intersects(test_geom, pts), dtype=bool)
        except Exception:
            pass

    from shapely.geometry import Point

    return np.array(
        [test_geom.intersects(Point(float(x), float(y))) for x, y in zip(xs, ys)],
        dtype=bool,
    )


def _candidate_pixel_window(geom, transform, width, height):
    try:
        minx, miny, maxx, maxy = geom.bounds
    except Exception:
        return 0, 0, 0, 0

    if not np.all(np.isfinite([minx, miny, maxx, maxy])):
        return 0, 0, 0, 0

    try:
        inv = ~transform
        cols = []
        rows = []
        for x, y in ((minx, miny), (minx, maxy), (maxx, miny), (maxx, maxy)):
            col, row = inv * (x, y)
            cols.append(col)
            rows.append(row)
    except Exception:
        return 0, 0, 0, 0

    col0 = int(math.floor(min(cols))) - 2
    col1 = int(math.ceil(max(cols))) + 2
    row0 = int(math.floor(min(rows))) - 2
    row1 = int(math.ceil(max(rows))) + 2

    col0 = max(0, col0)
    row0 = max(0, row0)
    col1 = min(width, col1)
    row1 = min(height, row1)

    if col1 <= col0 or row1 <= row0:
        return 0, 0, 0, 0

    return col0, row0, col1, row1


def main():
    out_dir = os.path.dirname(OUTPUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    for path in (OUTPUT_PATH, OUTPUT_PATH + "-wal", OUTPUT_PATH + "-shm"):
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    landuse = gpd.read_file(INPUT_VECTOR)

    with rasterio.open(INPUT_RASTER) as src:
        dem_masked = src.read(1, masked=True)
        dem_vals = np.ma.filled(dem_masked.astype("float64"), np.nan)
        valid_mask = np.isfinite(dem_vals)
        transform = src.transform
        width = int(src.width)
        height = int(src.height)
        raster_crs = src.crs

    if landuse.crs is None:
        if raster_crs is not None:
            landuse = landuse.set_crs(raster_crs, allow_override=True)
        else:
            landuse = landuse.set_crs(TARGET_CRS, allow_override=True)

    work = landuse
    if raster_crs is not None and not _crs_equal(work.crs, raster_crs):
        work = work.to_crs(raster_crs)

    source_ids = []
    landuse_vals = []
    counts = []
    means = []
    geoms = []

    for source_id, (_, row) in enumerate(work.iterrows(), start=1):
        source_ids.append(int(source_id))
        landuse_vals.append(row.get("landuse", None))

        geom = row.geometry
        geoms.append(geom)

        if geom is None or geom.is_empty:
            counts.append(0)
            means.append(np.nan)
            continue

        col0, row0, col1, row1 = _candidate_pixel_window(
            geom, transform, width, height
        )
        if col1 <= col0 or row1 <= row0:
            counts.append(0)
            means.append(np.nan)
            continue

        valid_sub = valid_mask[row0:row1, col0:col1]
        sub_r, sub_c = np.nonzero(valid_sub)

        if sub_r.size == 0:
            counts.append(0)
            means.append(np.nan)
            continue

        rows_idx = sub_r + row0
        cols_idx = sub_c + col0

        xs = (
            transform.c
            + transform.a * (cols_idx + 0.5)
            + transform.b * (rows_idx + 0.5)
        )
        ys = (
            transform.f
            + transform.d * (cols_idx + 0.5)
            + transform.e * (rows_idx + 0.5)
        )

        inside = _intersects_or_on_boundary(geom, xs, ys)

        if not np.any(inside):
            counts.append(0)
            means.append(np.nan)
            continue

        vals_sub = dem_vals[row0:row1, col0:col1]
        vals = vals_sub[sub_r[inside], sub_c[inside]]
        vals = vals[np.isfinite(vals)]

        if vals.size == 0:
            counts.append(0)
            means.append(np.nan)
        else:
            counts.append(int(vals.size))
            means.append(float(np.mean(vals)))

    if len(source_ids) == 0:
        out = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype="int64"),
                "landuse": pd.Series([], dtype="object"),
                "cell_count": pd.Series([], dtype="int64"),
                "mean_elevation": pd.Series([], dtype="float64"),
            },
            geometry=[],
            crs=work.crs if work.crs is not None else TARGET_CRS,
        )
    else:
        out = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(source_ids, dtype="int64"),
                "landuse": pd.Series(landuse_vals),
                "cell_count": pd.Series(counts, dtype="int64"),
                "mean_elevation": pd.Series(means, dtype="float64"),
            },
            geometry=geoms,
            crs=work.crs if work.crs is not None else TARGET_CRS,
        )

    if not _crs_equal(out.crs, TARGET_CRS):
        out = out.to_crs(TARGET_CRS)

    out = out[["source_id", "landuse", "cell_count", "mean_elevation", "geometry"]]
    out.to_file(OUTPUT_PATH, layer=OUTPUT_LAYER, driver="GPKG", index=False)


if __name__ == "__main__":
    main()