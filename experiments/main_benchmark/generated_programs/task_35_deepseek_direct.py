import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely.geometry import box
from shapely.ops import unary_union


AOI_PATH = "inputs/resource_005.gpkg"
IMG_MAY_PATH = "inputs/resource_000.tif"
IMG_NOV_PATH = "inputs/resource_001.tif"
MASK_MAY_PATH = "inputs/resource_002.tif"
MASK_NOV_PATH = "inputs/resource_003.tif"
MASK_PAIR_PATH = "inputs/resource_004.tif"
OUTPUT_PATH = "outputs/result.gpkg"


def read_image_bands(path, names):
    """Read named bands if descriptions exist, otherwise assume band order."""
    with rasterio.open(path) as src:
        desc = src.descriptions
        if desc and all(n in desc for n in names):
            idx = {n: desc.index(n) + 1 for n in names}
        else:
            idx = {n: i + 1 for i, n in enumerate(names)}

        arrays = {}
        valid = {}
        for name in names:
            band_idx = idx[name]
            arr = src.read(band_idx).astype(np.float64)
            mask = src.read_masks(band_idx) > 0
            arrays[name] = arr
            valid[name] = mask & np.isfinite(arr)

        return src.transform, src.width, src.height, arrays, valid


def read_single_band(path):
    with rasterio.open(path) as src:
        return src.read(1)


def compute_ndvi(b4, b8, valid_b4, valid_b8):
    denom = b8 + b4
    good = valid_b4 & valid_b8 & (np.abs(denom) > 1e-6)
    ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
    ndvi[good] = (b8[good] - b4[good]) / denom[good]
    return ndvi, good


def pixel_centers(transform, width, height):
    cols = np.arange(width, dtype=np.float64) + 0.5
    rows = np.arange(height, dtype=np.float64) + 0.5
    col_grid, row_grid = np.meshgrid(cols, rows)
    x = transform.a * col_grid + transform.b * row_grid + transform.c
    y = transform.d * col_grid + transform.e * row_grid + transform.f
    return x, y


def safe_mean(values, support):
    count = int(np.count_nonzero(support))
    if count == 0:
        return np.nan, count
    return float(np.mean(values[support])), count


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    # Load AOI and reproject explicitly to the task CRS.
    aoi = gpd.read_file(AOI_PATH, engine="pyogrio")
    aoi_32650 = aoi.to_crs("EPSG:32650")
    union_geom = unary_union(aoi_32650.geometry.values)
    minx, miny, maxx, maxy = union_geom.bounds

    # 3 columns x 3 rows, north-to-south and west-to-east, IDs 1..9.
    cell_w = (maxx - minx) / 3.0
    cell_h = (maxy - miny) / 3.0

    grid_cells = []
    for row in range(3):
        for col in range(3):
            grid_id = row * 3 + col + 1
            left = minx + col * cell_w
            right = left + cell_w
            top = maxy - row * cell_h
            bottom = top - cell_h
            geom = box(left, bottom, right, top)
            grid_cells.append((grid_id, left, bottom, right, top, geom))

    # Images.
    transform, width, height, may_arrays, may_valid = read_image_bands(
        IMG_MAY_PATH, ["B3", "B4", "B8"]
    )
    _, _, _, nov_arrays, nov_valid = read_image_bands(
        IMG_NOV_PATH, ["B3", "B4", "B8"]
    )

    may_ndvi, may_ndvi_good = compute_ndvi(
        may_arrays["B4"],
        may_arrays["B8"],
        may_valid["B4"],
        may_valid["B8"],
    )
    nov_ndvi, nov_ndvi_good = compute_ndvi(
        nov_arrays["B4"],
        nov_arrays["B8"],
        nov_valid["B4"],
        nov_valid["B8"],
    )

    mask_may = read_single_band(MASK_MAY_PATH)
    mask_nov = read_single_band(MASK_NOV_PATH)
    mask_pair = read_single_band(MASK_PAIR_PATH)

    may_ref_valid = mask_may == 1
    nov_ref_valid = mask_nov == 1
    pair_ref_valid = mask_pair == 1

    x, y = pixel_centers(transform, width, height)

    field_order = [
        "grid_id",
        "n_total",
        "may_valid_ratio",
        "nov_valid_ratio",
        "pair_valid_ratio",
        "may_own_mean",
        "nov_own_mean",
        "may_pair_mean",
        "nov_pair_mean",
        "own_difference",
        "paired_difference",
        "n_index_pair",
    ]

    rows = []
    geoms = []

    for grid_id, left, bottom, right, top, geom in grid_cells:
        inside = (
            (x >= left) & (x <= right) &
            (y >= bottom) & (y <= top)
        )
        n_total = int(np.count_nonzero(inside))

        if n_total > 0:
            may_valid_ratio = float(np.count_nonzero(inside & may_ref_valid) / n_total)
            nov_valid_ratio = float(np.count_nonzero(inside & nov_ref_valid) / n_total)
            pair_valid_ratio = float(np.count_nonzero(inside & pair_ref_valid) / n_total)
        else:
            may_valid_ratio = np.nan
            nov_valid_ratio = np.nan
            pair_valid_ratio = np.nan

        may_own_support = inside & may_ref_valid & may_ndvi_good
        nov_own_support = inside & nov_ref_valid & nov_ndvi_good

        may_own_mean, _ = safe_mean(may_ndvi, may_own_support)
        nov_own_mean, _ = safe_mean(nov_ndvi, nov_own_support)

        common_support = (
            inside & pair_ref_valid & may_ndvi_good & nov_ndvi_good
        )
        n_index_pair = int(np.count_nonzero(common_support))

        if n_index_pair > 0:
            may_pair_mean = float(np.mean(may_ndvi[common_support]))
            nov_pair_mean = float(np.mean(nov_ndvi[common_support]))
        else:
            may_pair_mean = np.nan
            nov_pair_mean = np.nan

        if np.isfinite(nov_own_mean) and np.isfinite(may_own_mean):
            own_difference = float(nov_own_mean - may_own_mean)
        else:
            own_difference = np.nan

        if np.isfinite(nov_pair_mean) and np.isfinite(may_pair_mean):
            paired_difference = float(nov_pair_mean - may_pair_mean)
        else:
            paired_difference = np.nan

        rows.append({
            "grid_id": int(grid_id),
            "n_total": n_total,
            "may_valid_ratio": may_valid_ratio,
            "nov_valid_ratio": nov_valid_ratio,
            "pair_valid_ratio": pair_valid_ratio,
            "may_own_mean": may_own_mean,
            "nov_own_mean": nov_own_mean,
            "may_pair_mean": may_pair_mean,
            "nov_pair_mean": nov_pair_mean,
            "own_difference": own_difference,
            "paired_difference": paired_difference,
            "n_index_pair": n_index_pair,
        })
        geoms.append(geom)

    df = pd.DataFrame(rows, columns=field_order)
    gdf = gpd.GeoDataFrame(df, geometry=geoms, crs="EPSG:32650")

    gdf.to_file(
        OUTPUT_PATH,
        layer="grid_stats",
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )


if __name__ == "__main__":
    main()