import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio import features
from shapely.geometry import box


AOI_PATH = "inputs/resource_000.gpkg"
IMG_MAY_PATH = "inputs/resource_001.tif"
IMG_NOV_PATH = "inputs/resource_002.tif"
MASK_PAIR_PATH = "inputs/resource_003.tif"
OUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
ROWS = 4
COLS = 4


def band_index(ds, name):
    if ds.descriptions:
        for i, desc in enumerate(ds.descriptions, start=1):
            if desc == name:
                return i
    fallback = {"B3": 1, "B4": 2, "B8": 3}
    return fallback[name]


def read_band(ds, name):
    idx = band_index(ds, name)
    return ds.read(idx, masked=True).astype("float64")


def compute_ndvi(b4_masked, b8_masked):
    b4 = b4_masked.data
    b8 = b8_masked.data
    denom = b8 + b4

    valid = (~b4_masked.mask) & (~b8_masked.mask)
    valid &= np.isfinite(b4) & np.isfinite(b8)
    valid &= np.isfinite(denom) & (np.abs(denom) > 1e-6)

    ndvi = np.full(b4.shape, np.nan, dtype="float64")
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    aoi = gpd.read_file(AOI_PATH)
    aoi = aoi.to_crs(TARGET_CRS)

    try:
        aoi_union = aoi.geometry.unary_union
    except AttributeError:
        aoi_union = aoi.geometry.union_all()

    minx, miny, maxx, maxy = aoi_union.bounds
    cell_width = (maxx - minx) / COLS
    cell_height = (maxy - miny) / ROWS

    grid_geoms = []
    grid_ids = []
    for row in range(ROWS):
        y_top = maxy - row * cell_height
        y_bottom = y_top - cell_height
        for col in range(COLS):
            x_left = minx + col * cell_width
            x_right = x_left + cell_width
            grid_geoms.append(box(x_left, y_bottom, x_right, y_top))
            grid_ids.append(row * COLS + col + 1)

    with rasterio.open(IMG_MAY_PATH) as ds_may:
        b4_may = read_band(ds_may, "B4")
        b8_may = read_band(ds_may, "B8")
        transform = ds_may.transform
        height = ds_may.height
        width = ds_may.width

    with rasterio.open(IMG_NOV_PATH) as ds_nov:
        b4_nov = read_band(ds_nov, "B4")
        b8_nov = read_band(ds_nov, "B8")

    with rasterio.open(MASK_PAIR_PATH) as ds_mask:
        mask_pair = ds_mask.read(1).astype("float64")

    ndvi_may, valid_may = compute_ndvi(b4_may, b8_may)
    ndvi_nov, valid_nov = compute_ndvi(b4_nov, b8_nov)

    mask_valid = np.isfinite(mask_pair) & (mask_pair == 1)
    pair_valid = valid_may & valid_nov & mask_valid

    delta = np.full((height, width), np.nan, dtype="float64")
    delta[pair_valid] = ndvi_nov[pair_valid] - ndvi_may[pair_valid]

    n_pair = []
    may_mean = []
    nov_mean = []
    delta_mean = []

    for geom in grid_geoms:
        inside = features.geometry_mask(
            [geom.__geo_interface__],
            out_shape=(height, width),
            transform=transform,
            invert=False,
            all_touched=False,
        )
        sel = pair_valid & inside
        count = int(np.count_nonzero(sel))
        n_pair.append(count)
        if count > 0:
            may_mean.append(float(np.mean(ndvi_may[sel])))
            nov_mean.append(float(np.mean(ndvi_nov[sel])))
            delta_mean.append(float(np.mean(delta[sel])))
        else:
            may_mean.append(None)
            nov_mean.append(None)
            delta_mean.append(None)

    result = gpd.GeoDataFrame(
        {
            "grid_id": grid_ids,
            "n_pair": n_pair,
            "may_mean": may_mean,
            "nov_mean": nov_mean,
            "delta_mean": delta_mean,
            "geometry": grid_geoms,
        },
        crs=TARGET_CRS,
    )

    result.to_file(OUT_PATH, driver="GPKG", layer="result", index=False)


if __name__ == "__main__":
    main()