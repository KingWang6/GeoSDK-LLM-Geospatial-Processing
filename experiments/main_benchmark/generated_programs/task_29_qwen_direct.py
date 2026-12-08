import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view

# Load the DSM raster
with rasterio.open("inputs/resource_000.tif") as src:
    data = src.read(1)
    transform = src.transform
    crs = src.crs
    nodata = src.nodata
    height = src.height
    width = src.width

# Determine valid mask
if nodata is not None:
    valid = (data != nodata) & np.isfinite(data.astype(np.float64))
else:
    valid = np.isfinite(data.astype(np.float64))

# Convert to float64, mark invalid as NaN
data_float = data.astype(np.float64)
data_float[~valid] = np.nan

# 7x7 focal window parameters
size = 7
half = size // 2  # 3

# Pad with NaN so that border pixels naturally become invalid
padded = np.full((height + 2 * half, width + 2 * half), np.nan, dtype=np.float64)
padded[half:half + height, half:half + width] = data_float

# Create sliding windows view: shape (height, width, 7, 7)
windows = sliding_window_view(padded, (size, size))

# Check if any NaN exists in each window
has_nan = np.any(np.isnan(windows), axis=(2, 3))

# Compute focal max and min
focal_max = np.nanmax(windows, axis=(2, 3))
focal_min = np.nanmin(windows, axis=(2, 3))

# Where window contains any NaN, result is invalid
focal_max[has_nan] = np.nan
focal_min[has_nan] = np.nan

# Compute relief = max - min
relief = focal_max - focal_min

# Reclassify: <100 -> 1, [100,200) -> 2, >=200 -> 3
result = np.full((height, width), np.nan, dtype=np.float64)
valid_relief = ~np.isnan(relief)
result[valid_relief & (relief < 100)] = 1.0
result[valid_relief & (relief >= 100) & (relief < 200)] = 2.0
result[valid_relief & (relief >= 200)] = 3.0

# Write output GeoTIFF
with rasterio.open(
    "outputs/result.tif",
    'w',
    driver='GTiff',
    height=height,
    width=width,
    count=1,
    dtype='float64',
    crs=crs,
    transform=transform,
    nodata=np.nan
) as dst:
    dst.write(result, 1)
    dst.descriptions = ('relief_class_7',)