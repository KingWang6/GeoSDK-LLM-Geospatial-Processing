import numpy as np
import rasterio
from rasterio.features import polygonize
import geopandas as gpd
from shapely.geometry import shape
from collections import deque

# Load input rasters
with rasterio.open("inputs/resource_000.tif") as src:
    img = src.read()
    transform = src.transform
    crs = src.crs

with rasterio.open("inputs/resource_001.tif") as src:
    mask = src.read(1)

# Extract bands (B3, B4, B8)
B3 = img[0].astype(np.float64)
B4 = img[1].astype(np.float64)
B8 = img[2].astype(np.float64)

# Compute NDWI = (B3 - B8) / (B3 + B8)
denominator = B3 + B8
ndwi = np.full(B3.shape, np.nan)

valid_denom = np.abs(denominator) > 1e-6
valid_mask = (mask == 1)
valid_ndwi = valid_denom & valid_mask

ndwi[valid_ndwi] = (B3[valid_ndwi] - B8[valid_ndwi]) / denominator[valid_ndwi]

# Water candidates: NDWI strictly > 0.1 AND valid
water = np.zeros(B3.shape, dtype=bool)
water[valid_ndwi] = ndwi[valid_ndwi] > 0.1

# 4-connected component labeling via BFS
height, width = B3.shape
labels = np.zeros((height, width), dtype=np.int32)
current_label = 0

for r in range(height):
    for c in range(width):
        if water[r, c] and labels[r, c] == 0:
            current_label += 1
            queue = deque([(r, c)])
            labels[r, c] = current_label
            while queue:
                cr, cc = queue.popleft()
                for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < height and 0 <= nc < width and water[nr, nc] and labels[nr, nc] == 0:
                        labels[nr, nc] = current_label
                        queue.append((nr, nc))

# Count pixels per component and record first pixel (north-to-south, west-to-east)
component_info = {}  # label -> [pixel_count, first_row, first_col]
for r in range(height):
    for c in range(width):
        lbl = labels[r, c]
        if lbl > 0:
            if lbl not in component_info:
                component_info[lbl] = [1, r, c]
            else:
                component_info[lbl][0] += 1

# Filter: keep components with >= 5 pixels
keep_labels = {lbl for lbl, info in component_info.items() if info[0] >= 5}

# Sort by first pixel: north-to-south (row asc), west-to-east (col asc)
sorted_labels = sorted(keep_labels, key=lambda lbl: (component_info[lbl][1], component_info[lbl][2]))

# Assign patch_id starting from 1
patch_id_map = {lbl: i + 1 for i, lbl in enumerate(sorted_labels)}

# Build patch raster with patch_id values
patch_raster = np.zeros((height, width), dtype=np.int32)
for r in range(height):
    for c in range(width):
        lbl = labels[r, c]
        if lbl in patch_id_map:
            patch_raster[r, c] = patch_id_map[lbl]

# Compute mean NDWI per patch (only valid NDWI pixels within patch)
mean_ndwi_map = {}
for pid in range(1, len(sorted_labels) + 1):
    sel = (patch_raster == pid) & valid_ndwi
    if sel.any():
        mean_ndwi_map[pid] = float(np.mean(ndwi[sel]))
    else:
        mean_ndwi_map[pid] = None

# Polygonize patches (4-connected, preserves holes)
geometries = []
for geom, value in polygonize(patch_raster, transform=transform):
    geometries.append((shape(geom), int(value)))

# Build output records
records = []
for geom, pid in geometries:
    lbl = sorted_labels[pid - 1]
    pc = component_info[lbl][0]
    area_m2 = float(pc * 100)
    mean_ndwi_val = mean_ndwi_map.get(pid)
    records.append({
        'patch_id': pid,
        'pixel_count': pc,
        'area_m2': area_m2,
        'mean_ndwi': mean_ndwi_val,
        'geometry': geom
    })

# Create GeoDataFrame and write to GeoPackage
gdf = gpd.GeoDataFrame(records, crs=crs)
gdf = gdf[['patch_id', 'pixel_count', 'area_m2', 'mean_ndwi', 'geometry']]
gdf.to_file("outputs/result.gpkg", driver="GPKG")