import numpy as np
from collections import deque
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
import geopandas as gpd

# Load rasters
with rasterio.open("inputs/resource_000.tif") as src:
    img_may = src.read()
    transform = src.transform
    crs = src.crs

with rasterio.open("inputs/resource_001.tif") as src:
    img_nov = src.read()

with rasterio.open("inputs/resource_002.tif") as src:
    mask_data = src.read()

# Extract bands: B3=idx0, B4=idx1, B8=idx2
B4_may = img_may[1].astype(np.float64)
B8_may = img_may[2].astype(np.float64)
B4_nov = img_nov[1].astype(np.float64)
B8_nov = img_nov[2].astype(np.float64)
mask_band = mask_data[0]

# Compute NDVI = (B8 - B4) / (B8 + B4); invalid if |denom| <= 1e-6
def compute_ndvi(b4, b8):
    denom = b8 + b4
    valid = np.abs(denom) > 1e-6
    ndvi = np.full(b4.shape, np.nan)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi

ndvi_may = compute_ndvi(B4_may, B8_may)
ndvi_nov = compute_ndvi(B4_nov, B8_nov)

# delta_ndvi = NDVI_nov - NDVI_may
delta_ndvi = ndvi_nov - ndvi_may

# Valid pixels: mask_pair == 1 AND both NDVI finite
valid_mask = (mask_band == 1) & np.isfinite(ndvi_may) & np.isfinite(ndvi_nov)

# Target: delta_ndvi <= -0.15
target = valid_mask & (delta_ndvi <= -0.15)

# 4-connected component labeling via BFS
def label_4connected(binary):
    rows, cols = binary.shape
    labels = np.zeros((rows, cols), dtype=np.int32)
    current_label = 0
    for r in range(rows):
        for c in range(cols):
            if binary[r, c] and labels[r, c] == 0:
                current_label += 1
                queue = deque([(r, c)])
                labels[r, c] = current_label
                while queue:
                    cr, cc = queue.popleft()
                    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < rows and 0 <= nc < cols and binary[nr, nc] and labels[nr, nc] == 0:
                            labels[nr, nc] = current_label
                            queue.append((nr, nc))
    return labels, current_label

labels, n_labels = label_4connected(target)

# Pixel counts per component (index 0 = background)
counts = np.bincount(labels.ravel())

# Filter: keep components with >= 20 pixels
keep_ids = [cid for cid in range(1, n_labels + 1) if counts[cid] >= 20]

# Find top-left pixel (northmost row, then westmost col in that row) for each kept component
comp_info = []
for comp_id in keep_ids:
    rows, cols = np.where(labels == comp_id)
    min_row = int(rows.min())
    min_col = int(cols[rows == min_row].min())
    comp_info.append((comp_id, min_row, min_col, int(counts[comp_id])))

# Sort by northmost (min_row), then westmost (min_col)
comp_info.sort(key=lambda x: (x[1], x[2]))

# Assign sequential patch_ids starting at 1
patch_map = {}  # comp_id -> patch_id
for i, (comp_id, _, _, _) in enumerate(comp_info):
    patch_map[comp_id] = i + 1

# Build output label array with new patch_ids
output_labels = np.zeros_like(labels)
for comp_id, patch_id in patch_map.items():
    output_labels[labels == comp_id] = patch_id

# Compute mean delta_ndvi per patch
patch_mean = {}
for comp_id, patch_id in patch_map.items():
    mask = (labels == comp_id)
    vals = delta_ndvi[mask]
    patch_mean[patch_id] = float(np.mean(vals))

# Polygonize (4-connected, preserve holes)
geometries = []
patch_ids_out = []
for geom, val in shapes(output_labels, mask=(output_labels > 0), connectivity=4, transform=transform):
    if val > 0:
        geometries.append(shape(geom))
        patch_ids_out.append(int(val))

# Build records
pid_to_comp = {pid: cid for cid, pid in patch_map.items()}

records = []
for geom, pid in zip(geometries, patch_ids_out):
    comp_id = pid_to_comp[pid]
    pc = int(counts[comp_id])
    records.append({
        'patch_id': pid,
        'pixel_count': pc,
        'area_m2': float(pc * 100),
        'mean_delta_ndvi': patch_mean[pid],
        'geometry': geom
    })

gdf = gpd.GeoDataFrame(records, crs=crs)
gdf = gdf.sort_values('patch_id').reset_index(drop=True)

# Write single-layer GeoPackage
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")