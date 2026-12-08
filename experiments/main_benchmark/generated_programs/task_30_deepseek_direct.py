import os
import numpy as np
import geopandas as gpd
import rasterio
from shapely.geometry import box
from shapely.ops import unary_union

AOI_PATH = "inputs/resource_000.gpkg"
MAY_PATH = "inputs/resource_001.tif"
NOV_PATH = "inputs/resource_002.tif"
MASK_PATH = "inputs/resource_003.tif"
OUT_PATH = "outputs/result.gpkg"
OUT_LAYER = "result"


def find_band_index(ds, name):
    descriptions = ds.descriptions
    if descriptions:
        for idx, desc in enumerate(descriptions, start=1):
            if desc is not None and str(desc).strip().lower() == name.lower():
                return idx
    fallback = {"B3": 1, "B4": 2, "B8": 3}
    if name in fallback:
        return fallback[name]
    raise ValueError(f"Band {name!r} not found")


def read_band(ds, idx):
    arr = ds.read(idx, masked=True).astype(np.float64)
    data = arr.filled(np.nan)
    valid = (~np.ma.getmaskarray(arr)) & np.isfinite(data)
    return data, valid


def ndvi_from_dataset(ds, b4_idx, b8_idx):
    b4, valid_b4 = read_band(ds, b4_idx)
    b8, valid_b8 = read_band(ds, b8_idx)
    denom = b8 + b4
    valid = valid_b4 & valid_b8 & (np.abs(denom) > 1e-6)
    ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


with rasterio.open(MAY_PATH) as src_may:
    may_b4_idx = find_band_index(src_may, "B4")
    may_b8_idx = find_band_index(src_may, "B8")
    may_ndvi, may_valid = ndvi_from_dataset(src_may, may_b4_idx, may_b8_idx)

    transform = src_may.transform
    height = src_may.height
    width = src_may.width
    shape = (height, width)

with rasterio.open(NOV_PATH) as src_nov:
    nov_b4_idx = find_band_index(src_nov, "B4")
    nov_b8_idx = find_band_index(src_nov, "B8")
    nov_ndvi, nov_valid = ndvi_from_dataset(src_nov, nov_b4_idx, nov_b8_idx)

    if (src_nov.height, src_nov.width) != shape:
        raise ValueError("May and November rasters do not share the same grid")

with rasterio.open(MASK_PATH) as src_mask:
    mask_data = src_mask.read(1, masked=False).astype(np.float64)
    if mask_data.shape != shape:
        raise ValueError("mask_pair does not share the same grid as the imagery")

pair_valid = np.isfinite(mask_data) & (mask_data == 1.0)
compare_valid = may_valid & nov_valid & pair_valid

difference = np.full(shape, np.nan, dtype=np.float64)
difference[compare_valid] = nov_ndvi[compare_valid] - may_ndvi[compare_valid]

decrease_mask = compare_valid & (difference <= -0.2)
increase_mask = compare_valid & (difference >= 0.2)
stable_mask = compare_valid & (difference > -0.2) & (difference < 0.2)

aoi = gpd.read_file(AOI_PATH)
if aoi.crs is None:
    aoi = aoi.set_crs("EPSG:4326")
if str(aoi.crs).upper() != "EPSG:32650":
    aoi = aoi.to_crs("EPSG:32650")

aoi_union = unary_union(aoi.geometry.values)
xmin, ymin, xmax, ymax = aoi_union.bounds

cell_width = (xmax - xmin) / 2.0
cell_height = (ymax - ymin) / 2.0

rows = np.arange(height, dtype=np.float64) + 0.5
cols = np.arange(width, dtype=np.float64) + 0.5
xx = transform.c + cols[None, :] * transform.a + rows[:, None] * transform.b
yy = transform.f + cols[None, :] * transform.d + rows[:, None] * transform.e

records = []

for row_idx in range(2):
    for col_idx in range(2):
        grid_id = row_idx * 2 + col_idx + 1

        x0 = xmin + col_idx * cell_width
        x1 = xmax if col_idx == 1 else xmin + (col_idx + 1) * cell_width
        y1 = ymax if row_idx == 0 else ymax - row_idx * cell_height
        y0 = ymin if row_idx == 1 else ymax - (row_idx + 1) * cell_height

        inside = (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)
        base = compare_valid & inside

        n_pair = int(np.count_nonzero(base))
        n_decrease = int(np.count_nonzero(base & decrease_mask))
        n_stable = int(np.count_nonzero(base & stable_mask))
        n_increase = int(np.count_nonzero(base & increase_mask))

        records.append(
            {
                "grid_id": grid_id,
                "n_pair": n_pair,
                "n_decrease": n_decrease,
                "n_stable": n_stable,
                "n_increase": n_increase,
                "geometry": box(x0, y0, x1, y1),
            }
        )

result = gpd.GeoDataFrame(
    records,
    columns=[
        "grid_id",
        "n_pair",
        "n_decrease",
        "n_stable",
        "n_increase",
        "geometry",
    ],
    geometry="geometry",
    crs="EPSG:32650",
)

for field in ["grid_id", "n_pair", "n_decrease", "n_stable", "n_increase"]:
    result[field] = result[field].astype("int64")

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
if os.path.exists(OUT_PATH):
    os.remove(OUT_PATH)

result.to_file(OUT_PATH, layer=OUT_LAYER, driver="GPKG", index=False)