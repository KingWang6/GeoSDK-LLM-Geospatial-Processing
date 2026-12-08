import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape
from collections import deque
import os

os.makedirs("outputs", exist_ok=True)

# Load the DSM raster
with rasterio.open("inputs/resource_000.tif") as src:
    data = src.read(1).astype(np.float64)
    transform = src.transform
    crs = src.crs
    nodata = src.nodata

rows, cols = data.shape

# Create valid mask
valid = np.isfinite(data)
if nodata is not None and not np.isnan(nodata):
    valid = valid & (data != nodata)

# Pad data and valid for 3x3 neighborhood
data_padded = np.pad(data, 1, mode='constant', constant_values=0)
valid_padded = np.pad(valid, 1, mode='constant', constant_values=False)

# Check if all 9 neighbors are valid (for Horn slope)
neighbor_valid = np.ones((rows, cols), dtype=bool)
for dr in range(-1, 2):
    for dc in range(-1, 2):
        neighbor_valid &= valid_padded[1 + dr:1 + dr + rows, 1 + dc:1 + dc + cols]

# Horn slope: z1..z9 north-to-south, west-to-east
z1 = data_padded[0:rows, 0:cols]
z2 = data_padded[0:rows, 1:cols + 1]
z3 = data_padded[0:rows, 2:cols + 2]
z4 = data_padded[1:rows + 1, 0:cols]
z5 = data_padded[1:rows + 1, 1:cols + 1]
z6 = data_padded[1:rows + 1, 2:cols + 2]
z7 = data_padded[2:rows + 2, 0:cols]
z8 = data_padded[2:rows + 2, 1:cols + 1]
z9 = data_padded[2:rows + 2, 2:cols + 2]

gx = (z3 + 2 * z6 + z9 - z1 - 2 * z4 - z7) / 240.0
gy = (z1 + 2 * z2 + z3 - z7 - 2 * z8 - z9) / 240.0

slope_deg = np.degrees(np.arctan(np.sqrt(gx ** 2 + gy ** 2)))
slope_deg[~neighbor_valid] = np.nan

# Target: valid and slope >= 25 degrees
target = (slope_deg >= 25.0) & neighbor_valid

# 4-connected component labeling via BFS
labels = np.zeros((rows, cols), dtype=np.int32)
current_label = 0

for r in range(rows):
    for c in range(cols):
        if target[r, c] and labels[r, c] == 0:
            current_label += 1
            queue = deque([(r, c)])
            labels[r, c] = current_label
            while queue:
                cr, cc = queue.popleft()
                for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < rows and 0 <= nc < cols and target[nr, nc] and labels[nr, nc] == 0:
                        labels[nr, nc] = current_label
                        queue.append((nr, nc))

# Compute per-component stats; filter < 20 pixels; find sort key
component_info = {}
for label_id in range(1, current_label + 1):
    mask = labels == label_id
    pixel_count = int(mask.sum())
    if pixel_count < 20:
        continue
    # Northernmost then westernmost pixel
    rows_in_comp = np.where(mask.any(axis=1))[0]
    min_row = int(rows_in_comp[0])
    cols_in_min_row = np.where(mask[min_row])[0]
    min_col = int(cols_in_min_row[0])
    mean_slope = float(np.nanmean(slope_deg[mask]))
    component_info[label_id] = {
        'pixel_count': pixel_count,
        'area_m2': float(pixel_count * 900),
        'mean_slope_deg': mean_slope,
        'sort_key': (min_row, min_col),
    }

# Sort by (min_row, min_col) and assign patch_id starting at 1
sorted_labels = sorted(component_info.keys(), key=lambda x: component_info[x]['sort_key'])

# Build output label array with new patch_ids
output_labels = np.zeros((rows, cols), dtype=np.int32)
for new_id, old_label in enumerate(sorted_labels, start=1):
    output_labels[labels == old_label] = new_id

# Polygonize (connectivity=4 preserves holes)
geometries = []
for geom, value in shapes(output_labels, mask=(output_labels > 0), connectivity=4, transform=transform):
    if value > 0:
        geometries.append((shape(geom), int(value)))

# Build records
records = []
for geom, patch_id in geometries:
    old_label = sorted_labels[patch_id - 1]
    info = component_info[old_label]
    records.append({
        'patch_id': patch_id,
        'pixel_count': info['pixel_count'],
        'area_m2': info['area_m2'],
        'mean_slope_deg': info['mean_slope_deg'],
        'geometry': geom,
    })

if records:
    gdf = gpd.GeoDataFrame(records, crs=crs)
else:
    gdf = gpd.GeoDataFrame(
        columns=['patch_id', 'pixel_count', 'area_m2', 'mean_slope_deg', 'geometry'],
        crs=crs,
    )

gdf = gdf[['patch_id', 'pixel_count', 'area_m2', 'mean_slope_deg', 'geometry']]
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")