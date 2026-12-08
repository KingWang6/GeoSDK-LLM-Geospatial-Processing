import os
import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view

# Ensure output directory exists
os.makedirs("outputs", exist_ok=True)

# Load input raster
with rasterio.open("inputs/resource_000.tif") as src:
    data = src.read(1).astype(np.float64)
    transform = src.transform
    crs = src.crs
    nodata = src.nodata
    h, w = data.shape

# Convert NoData to NaN for uniform handling
if nodata is not None:
    data[data == nodata] = np.nan

# Compute 5x5 focal max and min using sliding window view
# Pad with NaN so that border pixels (outer 2-pixel ring) naturally become invalid
padded = np.full((h + 4, w + 4), np.nan)
padded[2:h + 2, 2:w + 2] = data

windows = sliding_window_view(padded, (5, 5))
# shape: (h, w, 5, 5)

# np.max/np.min propagate NaN: if any cell in window is NaN, result is NaN
focal_max = np.max(windows, axis=(2, 3))
focal_min = np.min(windows, axis=(2, 3))

# Relief = max - min (NaN where window is incomplete)
relief = focal_max - focal_min

# Classify: <50 → 1, [50,150) → 2, ≥150 → 3, invalid → NaN
result = np.full((h, w), np.nan)
valid = ~np.isnan(relief)
result[valid & (relief < 50)] = 1.0
result[valid & (relief >= 50) & (relief < 150)] = 2.0
result[valid & (relief >= 150)] = 3.0

# Write output GeoTIFF
with rasterio.open(
    "outputs/result.tif",
    "w",
    driver="GTiff",
    height=h,
    width=w,
    count=1,
    dtype="float64",
    crs=crs,
    transform=transform,
    nodata=np.nan,
) as dst:
    dst.write(result, 1)
    dst.descriptions = ("relief_class",)