import os
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import LineString, MultiLineString, GeometryCollection, Point
from shapely.ops import unary_union
from shapely.prepared import prep

try:
    from shapely import intersects_xy as _intersects_xy
except Exception:
    _intersects_xy = None


AOI_PATH = "inputs/resource_004.gpkg"
BUS_PATH = "inputs/resource_000.gpkg"
MAY_PATH = "inputs/resource_001.tif"
NOV_PATH = "inputs/resource_002.tif"
MASK_PATH = "inputs/resource_003.tif"
OUT_PATH = "outputs/result.gpkg"


def find_band(ds, name, fallback):
    descs = ds.descriptions
    if descs:
        for i, d in enumerate(descs, start=1):
            if d is not None and d.strip().lower() == name.lower():
                return i

    for i in range(1, ds.count + 1):
        tags = ds.tags(i)
        for key in ("NAME", "name", "band_name", "BandName"):
            val = tags.get(key)
            if val is not None and str(val).strip().lower() == name.lower():
                return i
    return fallback


def read_band(ds, name, fallback):
    idx = find_band(ds, name, fallback)
    m = ds.read(idx, masked=True)
    data = m.astype(np.float64).filled(np.nan)
    valid = ~np.ma.getmaskarray(m)
    valid &= np.isfinite(data)
    return data, valid


def safe_ndvi(b8, b4, v8, v4):
    den = b8 + b4
    valid = v8 & v4 & np.isfinite(den) & (np.abs(den) > 1e-6)
    ndvi = np.full(den.shape, np.nan, dtype=np.float64)
    np.divide(b8 - b4, den, out=ndvi, where=valid)
    valid = valid & np.isfinite(ndvi)
    ndvi[~valid] = np.nan
    return ndvi, valid


def check_grid(ds, transform, crs, width, height, label):
    if ds.width != width or ds.height != height:
        raise ValueError(f"{label} grid size mismatch")
    if ds.crs != crs:
        raise ValueError(f"{label} CRS mismatch")
    if not np.allclose(
        np.array(tuple(ds.transform), dtype=float),
        np.array(tuple(transform), dtype=float),
        atol=1e-9,
    ):
        raise ValueError(f"{label} transform mismatch")


def extract_line_parts(geom):
    parts = []
    if geom is None or geom.is_empty:
        return parts

    if isinstance(geom, LineString):
        parts.append(geom)
    elif isinstance(geom, MultiLineString):
        parts.extend(list(geom.geoms))
    elif isinstance(geom, GeometryCollection):
        for g in geom.geoms:
            parts.extend(extract_line_parts(g))
    return parts


def as_multi_line(geom):
    if geom is None or geom.is_empty:
        return MultiLineString()

    if isinstance(geom, MultiLineString):
        return geom
    if isinstance(geom, LineString):
        return MultiLineString([geom])

    parts = extract_line_parts(geom)
    if not parts:
        return MultiLineString()
    return MultiLineString(parts)


def zonal_center_stats(geom, transform, width, height, common_valid, may_ndvi, nov_ndvi):
    if geom is None or geom.is_empty:
        return 0, None, None, None

    minx, miny, maxx, maxy = geom.bounds
    if not np.all(np.isfinite([minx, miny, maxx, maxy])):
        return 0, None, None, None

    if abs(transform.b) < 1e-12 and abs(transform.d) < 1e-12:
        try:
            win = from_bounds(minx, miny, maxx, maxy, transform)
            col_start = int(math.floor(win.col_off)) - 1
            col_end = int(math.ceil(win.col_off + win.width)) + 1
            row_start = int(math.floor(win.row_off)) - 1
            row_end = int(math.ceil(win.row_off + win.height)) + 1
        except Exception:
            col_start, row_start, col_end, row_end = 0, 0, width - 1, height - 1
    else:
        col_start, row_start, col_end, row_end = 0, 0, width - 1, height - 1

    col_start = max(0, min(width - 1, col_start))
    col_end = max(0, min(width - 1, col_end))
    row_start = max(0, min(height - 1, row_start))
    row_end = max(0, min(height - 1, row_end))

    if col_end < col_start or row_end < row_start:
        return 0, None, None, None

    rows = np.arange(row_start, row_end + 1)
    cols = np.arange(col_start, col_end + 1)
    col_grid, row_grid = np.meshgrid(cols, rows)

    x = transform.a * (col_grid + 0.5) + transform.b * (row_grid + 0.5) + transform.c
    y = transform.d * (col_grid + 0.5) + transform.e * (row_grid + 0.5) + transform.f

    sl = np.s_[row_start:row_end + 1, col_start:col_end + 1]
    valid_sub = common_valid[sl]
    may_sub = may_ndvi[sl]
    nov_sub = nov_ndvi[sl]

    valid_flat = valid_sub.ravel()
    if not np.any(valid_flat):
        return 0, None, None, None

    x_flat = x.ravel()[valid_flat]
    y_flat = y.ravel()[valid_flat]
    may_flat = may_sub.ravel()[valid_flat]
    nov_flat = nov_sub.ravel()[valid_flat]

    if _intersects_xy is not None:
        inside = _intersects_xy(geom, x_flat, y_flat)
    else:
        pg = prep(geom)
        inside = np.array(
            [pg.intersects(Point(float(xx), float(yy))) for xx, yy in zip(x_flat, y_flat)],
            dtype=bool,
        )

    count = int(np.count_nonzero(inside))
    if count == 0:
        return 0, None, None, None

    selected_may = may_flat[inside]
    selected_nov = nov_flat[inside]

    may_mean = float(np.mean(selected_may))
    nov_mean = float(np.mean(selected_nov))
    delta_mean = float(np.mean(selected_nov - selected_may))

    return count, may_mean, nov_mean, delta_mean


def main():
    bus = gpd.read_file(BUS_PATH)
    aoi = gpd.read_file(AOI_PATH)

    if "source_id" not in bus.columns:
        bus["source_id"] = np.arange(len(bus), dtype="int64")
    else:
        bus["source_id"] = bus["source_id"].astype("int64")

    bus = bus[bus.geometry.notna()]
    aoi = aoi[aoi.geometry.notna()]

    bus32650 = bus.to_crs("EPSG:32650")
    aoi32650 = aoi.to_crs("EPSG:32650")

    aoi_geoms = [g for g in aoi32650.geometry if g is not None and not g.is_empty]
    aoi_union = unary_union(aoi_geoms) if aoi_geoms else None

    with rasterio.open(MAY_PATH) as ds:
        may_b3, may_v3 = read_band(ds, "B3", 1)
        may_b4, may_v4 = read_band(ds, "B4", 2)
        may_b8, may_v8 = read_band(ds, "B8", 3)
        transform = ds.transform
        crs = ds.crs
        width = ds.width
        height = ds.height

    with rasterio.open(NOV_PATH) as ds:
        check_grid(ds, transform, crs, width, height, "img_nov")
        nov_b3, nov_v3 = read_band(ds, "B3", 1)
        nov_b4, nov_v4 = read_band(ds, "B4", 2)
        nov_b8, nov_v8 = read_band(ds, "B8", 3)

    with rasterio.open(MASK_PATH) as ds:
        check_grid(ds, transform, crs, width, height, "mask_pair")
        mask_data, mask_valid = read_band(ds, "both_dates_valid_1", 1)

    may_ndvi, may_ndvi_valid = safe_ndvi(may_b8, may_b4, may_v8, may_v4)
    nov_ndvi, nov_ndvi_valid = safe_ndvi(nov_b8, nov_b4, nov_v8, nov_v4)

    mask_ok = mask_valid & np.isfinite(mask_data) & (mask_data == 1)
    common_valid = mask_ok & may_ndvi_valid & nov_ndvi_valid

    rows = []

    if aoi_union is not None and not aoi_union.is_empty:
        for sid, grp in bus32650.groupby("source_id", sort=False):
            src_geoms = [g for g in grp.geometry if g is not None and not g.is_empty]
            if not src_geoms:
                continue

            source_line = unary_union(src_geoms)
            clipped_raw = source_line.intersection(aoi_union)
            clipped_parts = extract_line_parts(clipped_raw)
            if not clipped_parts:
                continue

            line_inside = unary_union(clipped_parts)
            inside_length = float(line_inside.length)

            if not np.isfinite(inside_length) or inside_length <= 0.0:
                continue

            buffer_geom = line_inside.buffer(
                50.0,
                quad_segs=16,
                cap_style=1,
                join_style=1,
            )
            corridor = buffer_geom.intersection(aoi_union)
            corridor_area = (
                float(corridor.area)
                if corridor is not None and not corridor.is_empty
                else 0.0
            )

            n_pair, may_mean, nov_mean, delta_mean = zonal_center_stats(
                corridor,
                transform,
                width,
                height,
                common_valid,
                may_ndvi,
                nov_ndvi,
            )

            rows.append({
                "source_id": int(sid),
                "inside_length_m": inside_length,
                "corridor_m2": corridor_area,
                "n_pair": int(n_pair),
                "may_mean": may_mean,
                "nov_mean": nov_mean,
                "delta_mean": delta_mean,
                "geometry": as_multi_line(line_inside),
            })

    if rows:
        df = pd.DataFrame(rows)
        df["source_id"] = df["source_id"].astype("int64")
        df["n_pair"] = df["n_pair"].astype("int64")
        df["inside_length_m"] = df["inside_length_m"].astype("float64")
        df["corridor_m2"] = df["corridor_m2"].astype("float64")
        for c in ("may_mean", "nov_mean", "delta_mean"):
            df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")

        out = gpd.GeoDataFrame(df, geometry="geometry", crs="EPSG:32650")
    else:
        out = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype="int64"),
                "inside_length_m": pd.Series([], dtype="float64"),
                "corridor_m2": pd.Series([], dtype="float64"),
                "n_pair": pd.Series([], dtype="int64"),
                "may_mean": pd.Series([], dtype="float64"),
                "nov_mean": pd.Series([], dtype="float64"),
                "delta_mean": pd.Series([], dtype="float64"),
                "geometry": gpd.GeoSeries([], crs="EPSG:32650"),
            },
            geometry="geometry",
            crs="EPSG:32650",
        )

    out = out[[
        "source_id",
        "inside_length_m",
        "corridor_m2",
        "n_pair",
        "may_mean",
        "nov_mean",
        "delta_mean",
        "geometry",
    ]]

    out_dir = os.path.dirname(OUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    try:
        import pyogrio
        pyogrio.write_dataframe(
            out,
            OUT_PATH,
            layer="result",
            driver="GPKG",
            geometry_type="MultiLineString",
        )
    except Exception:
        if os.path.exists(OUT_PATH):
            os.remove(OUT_PATH)
        out.to_file(OUT_PATH, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()