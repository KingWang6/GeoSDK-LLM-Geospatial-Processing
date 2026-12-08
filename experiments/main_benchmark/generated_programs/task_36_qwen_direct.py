import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from shapely.ops import unary_union
import os

# Load vectors
bus_routes = gpd.read_file("inputs/resource_000.gpkg")
aoi_nj = gpd.read_file("inputs/resource_004.gpkg")

# Reproject to EPSG:32650
bus_routes = bus_routes.to_crs("EPSG:32650")
aoi_nj = aoi_nj.to_crs("EPSG:32650")

# Spatial filter: keep bus routes that intersect AOI
aoi_union = unary_union(aoi_nj.geometry)
bus_routes = bus_routes[bus_routes.geometry.intersects(aoi_union)].copy()

# Clip bus routes to AOI
clipped = gpd.clip(bus_routes, aoi_nj)
# Remove empty geometries and zero-length geometries (non-zero length intersection required)
clipped = clipped[~clipped.geometry.is_empty].copy()
clipped = clipped[clipped.geometry.length > 0].copy()

# Compute inside length
clipped['inside_length_m'] = clipped.geometry.length

# Buffer by 50m (quad_segs=16, round joins)
buffered = clipped.copy()
buffered['geometry'] = buffered.geometry.buffer(50, quad_segs=16, join_style=1)

# Dissolve by source_id
dissolved = buffered.dissolve(by='source_id').reset_index()

# Intersect with AOI to get corridors
corridors = gpd.clip(dissolved, aoi_nj)
corridors = corridors[~corridors.geometry.is_empty].copy()

# Compute corridor area
corridors['corridor_m2'] = corridors.geometry.area

# Load rasters
with rasterio.open("inputs/resource_001.tif") as src:
    img_may = src.read().astype(np.float64)
    transform = src.transform
    height = src.height
    width = src.width

with rasterio.open("inputs/resource_002.tif") as src:
    img_nov = src.read().astype(np.float64)

with rasterio.open("inputs/resource_003.tif") as src:
    mask_pair = src.read(1)

# Bands: B3=0, B4=1, B8=2
b4_may = img_may[1]
b8_may = img_may[2]
b4_nov = img_nov[1]
b8_nov = img_nov[2]

# NDVI = (B8 - B4) / (B8 + B4)
num_may = b8_may - b4_may
den_may = b8_may + b4_may
num_nov = b8_nov - b4_nov
den_nov = b8_nov + b4_nov

# Valid where |denominator| > 1e-6
valid_den_may = np.abs(den_may) > 1e-6
valid_den_nov = np.abs(den_nov) > 1e-6

# Compute NDVI (nan where invalid)
ndvi_may = np.where(valid_den_may, num_may / den_may, np.nan)
ndvi_nov = np.where(valid_den_nov, num_nov / den_nov, np.nan)

# Apply mask_pair (both_dates_valid_1): nonzero = valid
mask_valid = mask_pair != 0
ndvi_may = np.where(mask_valid, ndvi_may, np.nan)
ndvi_nov = np.where(mask_valid, ndvi_nov, np.nan)

# Common support: both NDVI values are finite
common_valid = np.isfinite(ndvi_may) & np.isfinite(ndvi_nov)

# Delta NDVI (nov - may)
delta_ndvi = ndvi_nov - ndvi_may

# Zonal statistics on corridors (pixel center coverage, all_touched=False)
results = []
for idx, row in corridors.iterrows():
    geom = row.geometry
    source_id = int(row['source_id'])

    if geom.is_empty:
        results.append({
            'source_id': source_id,
            'n_pair': 0,
            'may_mean': None,
            'nov_mean': None,
            'delta_mean': None
        })
        continue

    # Rasterize zone polygon (pixel center rule by default in GDAL rasterize)
    zone_mask = rasterize(
        [(geom, 1)],
        out_shape=(height, width),
        transform=transform,
        fill=0,
        dtype='uint8'
    )

    # Valid pixels: inside zone AND in common support
    valid = (zone_mask == 1) & common_valid

    count = int(valid.sum())
    if count == 0:
        results.append({
            'source_id': source_id,
            'n_pair': 0,
            'may_mean': None,
            'nov_mean': None,
            'delta_mean': None
        })
    else:
        may_mean = float(np.mean(ndvi_may[valid]))
        nov_mean = float(np.mean(ndvi_nov[valid]))
        delta_mean = float(np.mean(delta_ndvi[valid]))
        results.append({
            'source_id': source_id,
            'n_pair': count,
            'may_mean': may_mean,
            'nov_mean': nov_mean,
            'delta_mean': delta_mean
        })

# Create results DataFrame
stats_df = pd.DataFrame(results)

# Merge with clipped lines (geometry = line inside AOI)
clipped_reset = clipped.reset_index(drop=True)
final = clipped_reset.merge(stats_df, on='source_id', how='left')
final = final.merge(corridors[['source_id', 'corridor_m2']], on='source_id', how='left')

# Ensure correct types
final['source_id'] = final['source_id'].astype(int)
final['n_pair'] = final['n_pair'].fillna(0).astype(int)

# Select only required fields + geometry
output_fields = ['source_id', 'inside_length_m', 'corridor_m2', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean']
final = final[output_fields + ['geometry']]

# Create GeoDataFrame with correct CRS
final = gpd.GeoDataFrame(final, crs="EPSG:32650")

# Write output
os.makedirs("outputs", exist_ok=True)
final.to_file("outputs/result.gpkg", driver="GPKG")