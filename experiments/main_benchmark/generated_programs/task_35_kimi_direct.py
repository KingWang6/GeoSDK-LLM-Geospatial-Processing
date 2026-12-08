import os
import numpy as np
import geopandas as gpd
import rasterio
from rasterio import features
from shapely.geometry import box

AOI_PATH = "inputs/resource_005.gpkg"
IMG_MAY_PATH = "inputs/resource_000.tif"
IMG_NOV_PATH = "inputs/resource_001.tif"
MASK_MAY_PATH = "inputs/resource_002.tif"
MASK_NOV_PATH = "inputs/resource_003.tif"
MASK_PAIR_PATH = "inputs/resource_004.tif"
OUTPUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
EPS = 1e-6


def band_index(path, name):
    with rasterio.open(path) as src:
        desc = src.descriptions
        if desc and name in desc:
            return desc.index(name) + 1
    fallback = {"B3": 1, "B4": 2, "B8": 3}
    if name in fallback:
        return fallback[name]
    raise ValueError(f"Band {name} not found in {path}")


def compute_ndvi(b3, b4, b8, mask):
    denom = b8 + b4
    valid = (
        (mask == 1)
        & (np.abs(denom) > EPS)
        & np.isfinite(b3)
        & np.isfinite(b4)
        & np.isfinite(b8)
    )
    ndvi = np.full(b8.shape, np.nan, dtype=np.float64)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    aoi = gpd.read_file(AOI_PATH).to_crs(TARGET_CRS)
    xmin, ymin, xmax, ymax = aoi.total_bounds

    n_cols, n_rows = 3, 3
    cell_w = (xmax - xmin) / n_cols
    cell_h = (ymax - ymin) / n_rows

    geoms = []
    grid_ids = []
    for row in range(n_rows):
        for col in range(n_cols):
            gid = row * n_cols + col + 1
            cxmin = xmin + col * cell_w
            cxmax = xmin + (col + 1) * cell_w
            cymax = ymax - row * cell_h
            cymin = ymax - (row + 1) * cell_h
            geoms.append(box(cxmin, cymin, cxmax, cymax))
            grid_ids.append(gid)

    with rasterio.open(IMG_MAY_PATH) as src:
        transform = src.transform
        height, width = src.height, src.width

    label = features.rasterize(
        list(zip(geoms, grid_ids)),
        out_shape=(height, width),
        transform=transform,
        fill=0,
        all_touched=False,
        dtype=np.int32,
    )

    b3_may_i = band_index(IMG_MAY_PATH, "B3")
    b4_may_i = band_index(IMG_MAY_PATH, "B4")
    b8_may_i = band_index(IMG_MAY_PATH, "B8")
    b3_nov_i = band_index(IMG_NOV_PATH, "B3")
    b4_nov_i = band_index(IMG_NOV_PATH, "B4")
    b8_nov_i = band_index(IMG_NOV_PATH, "B8")

    with rasterio.open(IMG_MAY_PATH) as src:
        b3_may = src.read(b3_may_i).astype(np.float64)
        b4_may = src.read(b4_may_i).astype(np.float64)
        b8_may = src.read(b8_may_i).astype(np.float64)
    with rasterio.open(IMG_NOV_PATH) as src:
        b3_nov = src.read(b3_nov_i).astype(np.float64)
        b4_nov = src.read(b4_nov_i).astype(np.float64)
        b8_nov = src.read(b8_nov_i).astype(np.float64)

    with rasterio.open(MASK_MAY_PATH) as src:
        mask_may = src.read(1)
    with rasterio.open(MASK_NOV_PATH) as src:
        mask_nov = src.read(1)
    with rasterio.open(MASK_PAIR_PATH) as src:
        mask_pair = src.read(1)

    ndvi_may, may_valid = compute_ndvi(b3_may, b4_may, b8_may, mask_may)
    ndvi_nov, nov_valid = compute_ndvi(b3_nov, b4_nov, b8_nov, mask_nov)

    records = []
    for gid in range(1, 10):
        cell = label == gid
        n_total = int(np.count_nonzero(cell))

        if n_total == 0:
            records.append({
                "grid_id": gid,
                "n_total": 0,
                "may_valid_ratio": None,
                "nov_valid_ratio": None,
                "pair_valid_ratio": None,
                "may_own_mean": None,
                "nov_own_mean": None,
                "may_pair_mean": None,
                "nov_pair_mean": None,
                "own_difference": None,
                "paired_difference": None,
                "n_index_pair": 0,
            })
            continue

        may_valid_count = int(np.count_nonzero(cell & (mask_may == 1)))
        nov_valid_count = int(np.count_nonzero(cell & (mask_nov == 1)))
        pair_valid_count = int(np.count_nonzero(cell & (mask_pair == 1)))

        may_valid_ratio = may_valid_count / n_total
        nov_valid_ratio = nov_valid_count / n_total
        pair_valid_ratio = pair_valid_count / n_total

        may_own_mask = cell & may_valid
        may_own_mean = float(np.nanmean(ndvi_may[may_own_mask])) if np.any(may_own_mask) else None

        nov_own_mask = cell & nov_valid
        nov_own_mean = float(np.nanmean(ndvi_nov[nov_own_mask])) if np.any(nov_own_mask) else None

        pair_support = cell & may_valid & nov_valid & (mask_pair == 1)
        n_index_pair = int(np.count_nonzero(pair_support))

        if n_index_pair > 0:
            may_pair_mean = float(np.nanmean(ndvi_may[pair_support]))
            nov_pair_mean = float(np.nanmean(ndvi_nov[pair_support]))
        else:
            may_pair_mean = None
            nov_pair_mean = None

        own_difference = (nov_own_mean - may_own_mean) if (may_own_mean is not None and nov_own_mean is not None) else None
        paired_difference = (nov_pair_mean - may_pair_mean) if (may_pair_mean is not None and nov_pair_mean is not None) else None

        records.append({
            "grid_id": gid,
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

    required_fields = [
        "grid_id", "n_total", "may_valid_ratio", "nov_valid_ratio", "pair_valid_ratio",
        "may_own_mean", "nov_own_mean", "may_pair_mean", "nov_pair_mean",
        "own_difference", "paired_difference", "n_index_pair",
    ]

    gdf = gpd.GeoDataFrame(records, geometry=geoms, crs=TARGET_CRS)
    gdf = gdf[required_fields + ["geometry"]].reset_index(drop=True)
    gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="grid_stats")


if __name__ == "__main__":
    main()