import numpy as np
import rasterio
from rasterio.features import geometry_mask
import geopandas as gpd

# Load DEM raster
with rasterio.open("inputs/resource_001.tif") as src:
    dem = src.read(1).astype(np.float64)
    mask = src.read_masks(1)
    transform = src.transform
    crs = src.crs
    h, w = dem.shape

# Compute 3x3 focal max and min with proper NoData/edge handling
valid = mask.astype(bool)

# Pad valid mask and data for window access
padded_valid = np.pad(valid, 1, mode='constant', constant_values=False)
padded_dem = np.pad(dem, 1, mode='constant', constant_values=0.0)

# Determine which pixels have all 9 neighbors valid
all_valid = np.ones((h, w), dtype=bool)
for di in range(-1, 2):
    for dj in range(-1, 2):
        all_valid &= padded_valid[1 + di:1 + di + h, 1 + dj:1 + dj + w]

# Compute 3x3 window max and min
max_vals = np.full((h, w), -np.inf)
min_vals = np.full((h, w), np.inf)
for di in range(-1, 2):
    for dj in range(-1, 2):
        neighbor = padded_dem[1 + di:1 + di + h, 1 + dj:1 + dj + w]
        max_vals = np.maximum(max_vals, neighbor)
        min_vals = np.minimum(min_vals, neighbor)

# Relief = max - min where window is fully valid; NaN elsewhere
relief = np.full((h, w), np.nan)
relief[all_valid] = max_vals[all_valid] - min_vals[all_valid]

# Load landuse vector
landuse = gpd.read_file("inputs/resource_000.gpkg")

# Zonal statistics per polygon using pixel-center coverage
records = []
for idx, row in landuse.iterrows():
    geom = row.geometry
    # geometry_mask with all_touched=False uses pixel centers
    pixel_mask = geometry_mask(
        [geom], out_shape=(h, w), transform=transform,
        all_touched=False, invert=False
    )
    # Extract relief values at pixels inside polygon that are also valid
    valid_relief = relief[pixel_mask & ~np.isnan(relief)]
    count = int(len(valid_relief))
    mean_val = float(np.mean(valid_relief)) if count > 0 else None
    records.append({
        'source_id': int(row['source_id']),
        'landuse': row['landuse'],
        'relief_count': count,
        'mean_relief_m': mean_val,
    })

# Build output GeoDataFrame with only required fields + geometry
out_gdf = gpd.GeoDataFrame(
    records,
    geometry=landuse.geometry.values,
    crs=crs
)

# Write single-layer GeoPackage
out_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")