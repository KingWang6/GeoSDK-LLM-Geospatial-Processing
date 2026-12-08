import numpy as np
import rasterio
from rasterio.features import shapes
from scipy import ndimage
import geopandas as gpd
from shapely.geometry import shape
import os

# Load rasters
def load_raster(path):
    with rasterio.open(path) as src:
        data = src.read().astype(np.float64)
        transform = src.transform
        crs = src.crs
        nodata = src.nodata
    return data, transform, crs, nodata

img_may_data, transform, crs, nodata_may = load_raster("inputs/resource_000.tif")
img_nov_data, _, _, nodata_nov = load_raster("inputs/resource_001.tif")
mask_data, _, _, nodata_mask = load_raster("inputs/resource_002.tif")

# Bands: index 0=B3, 1=B4, 2=B8
b3_may = img_may_data[0]
b8_may = img_may_data[2]
b3_nov = img_nov_data[0]
b8_nov = img_nov_data[2]

# Compute NDWI = (B3 - B8) / (B3 + B8)
def compute_ndwi(b3, b8, nodata):
    valid = np.isfinite(b3) & np.isfinite(b8)
    if nodata is not None:
        valid &= (b3 != nodata) & (b8 != nodata)
    denom = b3 + b8
    valid &= (np.abs(denom) > 1e-6)
    ndwi = np.full(b3.shape, np.nan, dtype=np.float64)
    ndwi[valid] = (b3[valid] - b8[valid]) / denom[valid]
    return ndwi, valid

ndwi_may, valid_may = compute_ndwi(b3_may, b8_may, nodata_may)
ndwi_nov, valid_nov = compute_ndwi(b3_nov, b8_nov, nodata_nov)

# mask_pair: band 0, value 1 means both dates valid
mask_band = mask_data[0]
mask_valid = (mask_band == 1)

# Combined validity: both indices valid AND mask_pair == 1
combined_valid = valid_may & valid_nov & mask_valid

# Target: may_ndwi <= 0.1 AND nov_ndwi > 0.1
target = combined_valid & (ndwi_may <= 0.1) & (ndwi_nov > 0.1)

# Delta NDWI (nov - may)
delta_ndwi = np.full(ndwi_may.shape, np.nan, dtype=np.float64)
delta_ndwi[combined_valid] = ndwi_nov[combined_valid] - ndwi_may[combined_valid]

# 4-connected components
structure = np.array([[0, 1, 0],
                      [1, 1, 1],
                      [0, 1, 0]], dtype=np.int32)
labeled, num_features = ndimage.label(target, structure=structure)

# Filter components with >= 8 pixels
if num_features > 0:
    sizes = np.bincount(labeled.ravel())[1:]  # sizes for labels 1..num_features
    valid_labels = np.where(sizes >= 8)[0] + 1
else:
    valid_labels = np.array([], dtype=np.int32)

# For each valid component, find northernmost-westernmost pixel and compute stats
component_info = []
for label in valid_labels:
    rows, cols = np.where(labeled == label)
    min_row = rows.min()
    cols_in_min_row = cols[rows == min_row]
    min_col = cols_in_min_row.min()
    pixel_count = int(len(rows))
    deltas = delta_ndwi[rows, cols]
    if np.all(np.isnan(deltas)):
        mean_delta = None
    else:
        mean_delta = float(np.nanmean(deltas))
    component_info.append((int(min_row), int(min_col), int(label), pixel_count, mean_delta))

# Sort by northernmost (min_row), then westernmost (min_col)
component_info.sort(key=lambda x: (x[0], x[1]))

# Build output raster with sequential patch_ids
output_raster = np.zeros(labeled.shape, dtype=np.int32)
for i, (min_row, min_col, label, pixel_count, mean_delta) in enumerate(component_info):
    patch_id = i + 1
    output_raster[labeled == label] = patch_id

# Polygonize with 4-connectivity
geometries = []
for geom, value in shapes(output_raster, mask=(output_raster > 0), connectivity=4):
    if value > 0:
        geometries.append((geom, int(value)))

# Build records
records = []
for geom, patch_id in geometries:
    info = component_info[patch_id - 1]
    pixel_count = info[3]
    mean_delta = info[4]
    area_m2 = float(pixel_count * 100.0)  # 10m pixel -> 100 m²
    records.append({
        'patch_id': patch_id,
        'pixel_count': pixel_count,
        'area_m2': area_m2,
        'mean_delta_ndwi': mean_delta,
        'geometry': shape(geom)
    })

# Create GeoDataFrame and write
if records:
    gdf = gpd.GeoDataFrame(records, crs=crs)
else:
    gdf = gpd.GeoDataFrame(
        {'patch_id': [], 'pixel_count': [], 'area_m2': [], 'mean_delta_ndwi': []},
        geometry=[], crs=crs
    )

os.makedirs("outputs", exist_ok=True)
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")