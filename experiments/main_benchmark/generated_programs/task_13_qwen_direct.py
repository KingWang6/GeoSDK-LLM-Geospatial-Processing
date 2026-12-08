import numpy as np
import rasterio
from rasterio.features import connected_components, shapes
from shapely.geometry import shape
import geopandas as gpd
import os

# Paths
img_may_path = "inputs/resource_000.tif"
img_nov_path = "inputs/resource_001.tif"
mask_pair_path = "inputs/resource_002.tif"
output_path = "outputs/result.gpkg"

# Load rasters
with rasterio.open(img_may_path) as src:
    may_data = src.read()
    may_mask = src.read_masks()
    transform = src.transform
    crs = src.crs

with rasterio.open(img_nov_path) as src:
    nov_data = src.read()
    nov_mask = src.read_masks()

with rasterio.open(mask_pair_path) as src:
    mask_data = src.read()
    mask_mask = src.read_masks()

# Extract bands (B3=idx0, B4=idx1, B8=idx2)
B4_may = may_data[1].astype(np.float64)
B8_may = may_data[2].astype(np.float64)
B4_nov = nov_data[1].astype(np.float64)
B8_nov = nov_data[2].astype(np.float64)
mask_pair = mask_data[0]

# Input validity: both B4 and B8 must be valid
valid_input_may = (may_mask[1] > 0) & (may_mask[2] > 0)
valid_input_nov = (nov_mask[1] > 0) & (nov_mask[2] > 0)
valid_mask_pair = (mask_mask[0] > 0)

# Compute NDVI = (B8 - B4) / (B8 + B4), invalid if |denominator| <= 1e-6
def compute_ndvi(b4, b8, valid_input):
    numerator = b8 - b4
    denominator = b8 + b4
    valid = valid_input & (np.abs(denominator) > 1e-6)
    ndvi = np.full(numerator.shape, np.nan, dtype=np.float64)
    ndvi[valid] = numerator[valid] / denominator[valid]
    return ndvi, valid

ndvi_may, valid_ndvi_may = compute_ndvi(B4_may, B8_may, valid_input_may)
ndvi_nov, valid_ndvi_nov = compute_ndvi(B4_nov, B8_nov, valid_input_nov)

# Delta NDVI = nov - may
delta_ndvi = ndvi_nov - ndvi_may

# Condition: both NDVI >= 0.4, both valid, mask_pair == 1
cond = (valid_ndvi_may & valid_ndvi_nov &
        (ndvi_may >= 0.4) &
        (ndvi_nov >= 0.4) &
        (mask_pair == 1) &
        valid_mask_pair)

# 4-connected component labeling
labeled = connected_components(cond.astype(np.uint8), connectivity=4)

# Get component labels and pixel counts
unique_labels, counts = np.unique(labeled[labeled > 0], return_counts=True)

# Filter: at least 20 pixels
valid_components = unique_labels[counts >= 20]

# For each valid component: top-left pixel (northmost, westmost), pixel_count, mean delta
results = []
for label in valid_components:
    comp_mask = (labeled == label)
    rows, cols = np.where(comp_mask)
    min_row = int(rows.min())
    min_col = int(cols[rows == min_row].min())
    pixel_count = int(comp_mask.sum())
    mean_delta = np.nanmean(delta_ndvi[comp_mask])
    if np.isnan(mean_delta):
        mean_delta = None
    results.append({
        'label': int(label),
        'min_row': min_row,
        'min_col': min_col,
        'pixel_count': pixel_count,
        'mean_delta_ndvi': mean_delta
    })

# Sort by northmost (min_row), then westmost (min_col)
results.sort(key=lambda x: (x['min_row'], x['min_col']))

# Assign patch_id starting from 1
for i, r in enumerate(results):
    r['patch_id'] = i + 1

# Build labeled array with patch_ids for polygonization
valid_labeled = np.zeros(labeled.shape, dtype=np.int32)
for r in results:
    valid_labeled[labeled == r['label']] = r['patch_id']

# Polygonize (4-connected, preserve holes)
geometries = []
for geom, value in shapes(valid_labeled, mask=(valid_labeled > 0),
                          connectivity=4, transform=transform):
    geometries.append((shape(geom), int(value)))

# Build records
records = []
for geom, patch_id in geometries:
    r = next(x for x in results if x['patch_id'] == patch_id)
    records.append({
        'patch_id': patch_id,
        'pixel_count': r['pixel_count'],
        'area_m2': float(r['pixel_count'] * 100.0),
        'mean_delta_ndvi': r['mean_delta_ndvi'],
        'geometry': geom
    })

gdf = gpd.GeoDataFrame(records, crs=crs)

# Write single-layer GeoPackage
os.makedirs(os.path.dirname(output_path), exist_ok=True)
gdf.to_file(output_path, driver='GPKG', layer='result')