import numpy as np
import rasterio
from rasterio.transform import from_bounds
import os

# Input and output paths
input_path = "inputs/resource_000.tif"
output_path = "outputs/result.tif"

# Ensure output directory exists
os.makedirs(os.path.dirname(output_path), exist_ok=True)

# Read the DEM
with rasterio.open(input_path) as src:
    dem = src.read(1).astype(np.float64)
    nodata = src.nodata
    transform = src.transform
    crs = src.crs
    height, width = dem.shape

# Create a mask for valid cells
if nodata is not None:
    valid_mask = (dem != nodata) & np.isfinite(dem)
else:
    valid_mask = np.isfinite(dem)

# Pixel size (from transform)
dx = transform.a  # pixel width
dy = abs(transform.e)  # pixel height (absolute value)

# Compute slope using 3x3 Horn method
# Initialize slope array with NaN (will become NoData)
slope = np.full((height, width), np.nan, dtype=np.float64)

# Horn's method:
# dz/dx = ((z1 + 2*z2 + z3) - (z7 + 2*z8 + z9)) / (8 * dx)
# dz/dy = ((z3 + 2*z6 + z9) - (z1 + 2*z4 + z7)) / (8 * dy)
# Grid layout:
# z1 z2 z3
# z4 z5 z6
# z7 z8 z9

# For interior pixels (1 to height-2, 1 to width-2)
# We need all 8 neighbors to be valid
# Create a validity check: all 9 cells in 3x3 window must be valid

# Pad the valid mask to check borders
valid_padded = np.pad(valid_mask, 1, mode='constant', constant_values=False)

# Check if all 9 neighbors are valid for each cell
all_valid = np.ones((height, width), dtype=bool)
for di in range(-1, 2):
    for dj in range(-1, 2):
        shifted = valid_padded[1+di:1+di+height, 1+dj:1+dj+width]
        all_valid &= shifted

# Compute dz/dx and dz/dy using Horn's method
# z1=z[-1,-1], z2=z[-1,0], z3=z[-1,1]
# z4=z[0,-1],  z5=z[0,0], z6=z[0,1]
# z7=z[1,-1], z8=z[1,0], z9=z[1,1]

# Use padded dem for neighbor access
dem_padded = np.pad(dem, 1, mode='constant', constant_values=np.nan)

# Extract neighbors for all cells
z1 = dem_padded[0:height, 0:width]
z2 = dem_padded[0:height, 1:width+1]
z3 = dem_padded[0:height, 2:width+2]
z4 = dem_padded[1:height+1, 0:width]
z5 = dem_padded[1:height+1, 1:width+1]
z6 = dem_padded[1:height+1, 2:width+2]
z7 = dem_padded[2:height+2, 0:width]
z8 = dem_padded[2:height+2, 1:width+1]
z9 = dem_padded[2:height+2, 2:width+2]

# Horn's gradient
dzdx = ((z1 + 2.0*z2 + z3) - (z7 + 2.0*z8 + z9)) / (8.0 * dx)
dzdy = ((z3 + 2.0*z6 + z9) - (z1 + 2.0*z4 + z7)) / (8.0 * dy)

# Slope angle in degrees
slope_rad = np.arctan(np.sqrt(dzdx**2 + dzdy**2))
slope_deg = np.degrees(slope_rad)

# Apply validity mask - only compute where all neighbors are valid
slope[all_valid] = slope_deg[all_valid]

# Reclassify: <5 -> 1, [5,15) -> 2, >=15 -> 3
# Create output with NoData
output_nodata = 255
result = np.full((height, width), output_nodata, dtype=np.uint8)

# Only classify where slope is valid (not NaN)
valid_slope = ~np.isnan(slope)

# Class 1: slope < 5
result[valid_slope & (slope < 5.0)] = 1
# Class 2: 5 <= slope < 15
result[valid_slope & (slope >= 5.0) & (slope < 15.0)] = 2
# Class 3: slope >= 15
result[valid_slope & (slope >= 15.0)] = 3

# Write output GeoTIFF
with rasterio.open(
    output_path,
    'w',
    driver='GTiff',
    height=height,
    width=width,
    count=1,
    dtype='uint8',
    crs=crs,
    transform=transform,
    nodata=output_nodata,
) as dst:
    dst.write(result, 1)
    dst.set_band_description(1, 'slope_class')