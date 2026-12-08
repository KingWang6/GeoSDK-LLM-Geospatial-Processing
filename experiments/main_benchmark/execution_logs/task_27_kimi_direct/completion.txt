import os
import numpy as np
import geopandas as gpd
import rasterio
import pyogrio
from shapely.geometry import box

INPUTS = {
    "aoi_nj": "inputs/resource_000.gpkg",
    "img_may": "inputs/resource_001.tif",
    "img_nov": "inputs/resource_002.tif",
    "mask_pair": "inputs/resource_003.tif",
}
OUTPUT = "outputs/result.gpkg"
CRS_OUT = "EPSG:32650"
CELL_SIZE = 2550.0
COLS = 4
ROWS = 4
EPS = 1e-6


def compute_ndvi(b3, b4, b8):
    """Return NDVI array and a validity mask."""
    m3 = np.ma.getmaskarray(b3)
    m4 = np.ma.getmaskarray(b4)
    m8 = np.ma.getmaskarray(b8)

    denom = b8 + b4
    valid = (
        (~m3) & (~m4) & (~m8)
        & np.isfinite(b3.data) & np.isfinite(b4.data) & np.isfinite(b8.data)
        & (np.abs(denom.data) > EPS)
    )

    ndvi = np.full(b3.shape, np.nan, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi[valid] = (b8.data[valid] - b4.data[valid]) / denom.data[valid]
    return ndvi, valid


def pixel_center_slice(xmin, xmax, ymin, ymax, transform, width, height):
    """Return array slice [r0:r1, c0:c1] whose pixel centers lie inside the box."""
    a, c = transform.a, transform.c
    e, f = transform.e, transform.f

    # x = c + a * (col + 0.5)
    col_min = int(np.ceil((xmin - c) / a - 0.5 - 1e-9))
    col_max = int(np.floor((xmax - c) / a - 0.5 + 1e-9))

    # y = f + e * (row + 0.5), e < 0
    row_min = int(np.ceil((ymax - f) / e - 0.5 - 1e-9))
    row_max = int(np.floor((ymin - f) / e - 0.5 + 1e-9))

    c0 = max(col_min, 0)
    c1 = min(col_max + 1, width)
    r0 = max(row_min, 0)
    r1 = min(row_max + 1, height)

    if c0 >= c1 or r0 >= r1:
        return None
    return r0, r1, c0, c1


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    # AOI -> EPSG:32650 and build 4x4 grid (north-to-south, west-to-east IDs)
    aoi = gpd.read_file(INPUTS["aoi_nj"]).to_crs(CRS_OUT)
    minx, miny, maxx, maxy = aoi.total_bounds

    records = []
    for r in range(ROWS):
        ymax = maxy - r * CELL_SIZE
        ymin = ymax - CELL_SIZE
        for c in range(COLS):
            xmin = minx + c * CELL_SIZE
            xmax = xmin + CELL_SIZE
            grid_id = r * COLS + c + 1
            records.append({"grid_id": grid_id, "geometry": box(xmin, ymin, xmax, ymax)})
    grid = gpd.GeoDataFrame(records, crs=CRS_OUT)

    # Read imagery and mask
    with rasterio.open(INPUTS["img_may"]) as src:
        b3_may = src.read(1, masked=True)
        b4_may = src.read(2, masked=True)
        b8_may = src.read(3, masked=True)
        transform = src.transform
        width = src.width
        height = src.height

    with rasterio.open(INPUTS["img_nov"]) as src:
        b3_nov = src.read(1, masked=True)
        b4_nov = src.read(2, masked=True)
        b8_nov = src.read(3, masked=True)

    with rasterio.open(INPUTS["mask_pair"]) as src:
        mask_arr = src.read(1, masked=True)

    ndvi_may, valid_may = compute_ndvi(b3_may, b4_may, b8_may)
    ndvi_nov, valid_nov = compute_ndvi(b3_nov, b4_nov, b8_nov)

    mask_mask = np.ma.getmaskarray(mask_arr)
    mask_valid = (
        (~mask_mask)
        & np.isfinite(mask_arr.data)
        & (mask_arr.data == 1)
    )
    paired_valid = valid_may & valid_nov & mask_valid

    # Zonal statistics per grid cell using pixel centers
    n_pair_list = []
    may_mean_list = []
    nov_mean_list = []
    delta_mean_list = []

    for _, row in grid.iterrows():
        xmin, ymin, xmax, ymax = row.geometry.bounds
        slc = pixel_center_slice(xmin, xmax, ymin, ymax, transform, width, height)
        if slc is None:
            n_pair_list.append(0)
            may_mean_list.append(np.nan)
            nov_mean_list.append(np.nan)
            delta_mean_list.append(np.nan)
            continue

        r0, r1, c0, c1 = slc
        sub_paired = paired_valid[r0:r1, c0:c1]
        n = int(np.count_nonzero(sub_paired))
        n_pair_list.append(n)

        if n > 0:
            may_sum = np.nansum(ndvi_may[r0:r1, c0:c1][sub_paired])
            nov_sum = np.nansum(ndvi_nov[r0:r1, c0:c1][sub_paired])
            may_mean = float(may_sum / n)
            nov_mean = float(nov_sum / n)
            delta_mean = float((nov_sum - may_sum) / n)
            may_mean_list.append(may_mean)
            nov_mean_list.append(nov_mean)
            delta_mean_list.append(delta_mean)
        else:
            may_mean_list.append(np.nan)
            nov_mean_list.append(np.nan)
            delta_mean_list.append(np.nan)

    grid["n_pair"] = n_pair_list
    grid["may_mean"] = may_mean_list
    grid["nov_mean"] = nov_mean_list
    grid["delta_mean"] = delta_mean_list

    out = grid[["grid_id", "n_pair", "may_mean", "nov_mean", "delta_mean", "geometry"]]

    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)
    out.to_file(OUTPUT, driver="GPKG", layer="grid", engine="pyogrio")


if __name__ == "__main__":
    main()