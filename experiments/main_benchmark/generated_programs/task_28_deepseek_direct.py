import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import box

AOI_PATH = "inputs/resource_000.gpkg"
IMG_PATH = "inputs/resource_001.tif"
DSM_PATH = "inputs/resource_002.tif"
OUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def get_band_index(src, name, default):
    descriptions = src.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions, start=1):
            if desc is None:
                continue
            d = str(desc).strip()
            if d == name or d.startswith(name + " ") or d.startswith(name + "(") or d.split()[0] == name:
                return i
    for i in range(1, src.count + 1):
        tags = src.tags(i)
        for key in ("BAND_NAME", "band_name", "name", "description", "DESCRIPTION"):
            val = tags.get(key)
            if val is None:
                continue
            if str(val).strip() == name:
                return i
    return default


def center_coordinates(transform, width, height):
    rows, cols = np.indices((height, width))
    cols_f = cols.astype(np.float64) + 0.5
    rows_f = rows.astype(np.float64) + 0.5
    x = transform.a * cols_f + transform.b * rows_f + transform.c
    y = transform.d * cols_f + transform.e * rows_f + transform.f
    return x, y


def zonal_centers(xs, ys, values, valid, bounds):
    xmin, ymin, xmax, ymax = bounds
    inside = (xs >= xmin) & (xs <= xmax) & (ys >= ymin) & (ys <= ymax)
    selected = inside & valid
    n = int(np.count_nonzero(selected))
    if n == 0:
        return 0, np.nan
    return n, float(np.mean(values[selected]))


def load_ndwi(path):
    with rasterio.open(path) as src:
        b3_idx = get_band_index(src, "B3", 1)
        b8_idx = get_band_index(src, "B8", 3)

        b3 = src.read(b3_idx, masked=True).astype(np.float64)
        b8 = src.read(b8_idx, masked=True).astype(np.float64)

        b3_data = np.ma.filled(b3, np.nan)
        b8_data = np.ma.filled(b8, np.nan)

        valid = (~np.ma.getmaskarray(b3)) & (~np.ma.getmaskarray(b8))
        valid = valid & np.isfinite(b3_data) & np.isfinite(b8_data)

        denominator = b3_data + b8_data
        valid = valid & (np.abs(denominator) > 1e-6)

        ndwi = np.full(b3_data.shape, np.nan, dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            np.divide(b3_data - b8_data, denominator, out=ndwi, where=valid)

        xs, ys = center_coordinates(src.transform, src.width, src.height)
        return xs, ys, ndwi, valid


def load_elevation(path):
    with rasterio.open(path) as src:
        elev_idx = get_band_index(src, "Elevation", 1)
        elev = src.read(elev_idx, masked=True).astype(np.float64)
        elev_data = np.ma.filled(elev, np.nan)

        valid = (~np.ma.getmaskarray(elev)) & np.isfinite(elev_data)

        xs, ys = center_coordinates(src.transform, src.width, src.height)
        return xs, ys, elev_data, valid


def main():
    aoi = gpd.read_file(AOI_PATH)
    if aoi.crs is None:
        aoi = aoi.set_crs("EPSG:4326")

    aoi_utm = aoi.to_crs(TARGET_CRS)
    minx, miny, maxx, maxy = [float(v) for v in aoi_utm.total_bounds]

    dx = (maxx - minx) / 2.0
    dy = (maxy - miny) / 2.0

    geoms = []
    cell_bounds = []
    grid_ids = []

    grid_id = 1
    for row in range(2):
        y_top = maxy - row * dy
        y_bottom = maxy - (row + 1) * dy
        for col in range(2):
            x_left = minx + col * dx
            x_right = minx + (col + 1) * dx
            geom = box(x_left, y_bottom, x_right, y_top)
            geoms.append(geom)
            cell_bounds.append(geom.bounds)
            grid_ids.append(grid_id)
            grid_id += 1

    img_x, img_y, ndwi, valid_ndwi = load_ndwi(IMG_PATH)
    dsm_x, dsm_y, elevation, valid_elevation = load_elevation(DSM_PATH)

    n_ndwi10 = []
    ndwi_mean = []
    n_dsm30 = []
    elevation_mean = []

    for bounds in cell_bounds:
        n, mean_value = zonal_centers(img_x, img_y, ndwi, valid_ndwi, bounds)
        n_ndwi10.append(n)
        ndwi_mean.append(mean_value)

        n, mean_value = zonal_centers(dsm_x, dsm_y, elevation, valid_elevation, bounds)
        n_dsm30.append(n)
        elevation_mean.append(mean_value)

    result = gpd.GeoDataFrame(
        {
            "grid_id": np.array(grid_ids, dtype=np.int64),
            "n_ndwi10": np.array(n_ndwi10, dtype=np.int64),
            "ndwi_mean": np.array(ndwi_mean, dtype=np.float64),
            "n_dsm30": np.array(n_dsm30, dtype=np.int64),
            "elevation_mean": np.array(elevation_mean, dtype=np.float64),
        },
        geometry=geoms,
        crs=TARGET_CRS,
    )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    try:
        result.to_file(
            OUT_PATH,
            layer="result",
            driver="GPKG",
            index=False,
            engine="pyogrio",
        )
    except Exception:
        if os.path.exists(OUT_PATH):
            os.remove(OUT_PATH)
        result.to_file(
            OUT_PATH,
            layer="result",
            driver="GPKG",
            index=False,
        )


if __name__ == "__main__":
    main()