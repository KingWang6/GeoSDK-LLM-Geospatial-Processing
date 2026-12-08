import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import box
import os

# Input paths
aoi_path = "inputs/resource_005.gpkg"
img_may_path = "inputs/resource_000.tif"
img_nov_path = "inputs/resource_001.tif"
mask_may_path = "inputs/resource_002.tif"
mask_nov_path = "inputs/resource_003.tif"
mask_pair_path = "inputs/resource_004.tif"
output_path = "outputs/result.gpkg"

# Load AOI and reproject to EPSG:32650
aoi = gpd.read_file(aoi_path)
aoi = aoi.to_crs("EPSG:32650")

# Get AOI bounding box in EPSG:32650
minx, miny, maxx, maxy = aoi.total_bounds

# Create 3x3 grid (3400m cells), north-to-south, west-to-east, IDs 1-9
cell_size = 3400.0
n_cols = 3
n_rows = 3

grid_geoms = []
grid_ids = []
for r in range(n_rows):
    for c in range(n_cols):
        x0 = minx + c * cell_size
        x1 = x0 + cell_size
        y1 = maxy - r * cell_size
        y0 = y1 - cell_size
        grid_geoms.append(box(x0, y0, x1, y1))
        grid_ids.append(r * n_cols + c + 1)

grid_gdf = gpd.GeoDataFrame(
    {"grid_id": grid_ids},
    geometry=grid_geoms,
    crs="EPSG:32650"
)

# Load rasters
with rasterio.open(img_may_path) as src:
    img_may = src.read().astype(np.float64)
    transform = src.transform
    height = src.height
    width = src.width

with rasterio.open(img_nov_path) as src:
    img_nov = src.read().astype(np.float64)

with rasterio.open(mask_may_path) as src:
    mask_may = src.read(1)

with rasterio.open(mask_nov_path) as src:
    mask_nov = src.read(1)

with rasterio.open(mask_pair_path) as src:
    mask_pair = src.read(1)

# Bands: index 0=B3, 1=B4, 2=B8
b4_may = img_may[1]
b8_may = img_may[2]
b4_nov = img_nov[1]
b8_nov = img_nov[2]

# Compute NDVI = (B8 - B4) / (B8 + B4)
# Invalid when |B8+B4| <= 1e-6 or inputs non-finite
denom_may = b8_may + b4_may
numer_may = b8_may - b4_may
valid_denom_may = (np.abs(denom_may) > 1e-6) & np.isfinite(denom_may) & np.isfinite(numer_may)

denom_nov = b8_nov + b4_nov
numer_nov = b8_nov - b4_nov
valid_denom_nov = (np.abs(denom_nov) > 1e-6) & np.isfinite(denom_nov) & np.isfinite(numer_nov)

ndvi_may = np.where(valid_denom_may, numer_may / denom_may, np.nan)
ndvi_nov = np.where(valid_denom_nov, numer_nov / denom_nov, np.nan)

# Ensure NDVI results are finite
valid_ndvi_may = np.isfinite(ndvi_may)
valid_ndvi_nov = np.isfinite(ndvi_nov)

# Valid masks: 1=valid, 0=invalid
valid_may = (mask_may == 1)
valid_nov = (mask_nov == 1)
valid_pair = (mask_pair == 1)

# Supports
# Own support: date valid AND NDVI valid
own_support_may = valid_may & valid_ndvi_may
own_support_nov = valid_nov & valid_ndvi_nov

# Pair index support: pair valid AND both NDVI valid
pair_index_support = valid_pair & valid_ndvi_may & valid_ndvi_nov

# Transform parameters
tx = transform[2]   # x origin (left edge of col 0)
ty = transform[5]   # y origin (top edge of row 0)
dx = transform[0]   # pixel width (positive)
dy = transform[4]   # pixel height (negative)

# Compute statistics per grid cell
results = []
for idx in range(len(grid_gdf)):
    grid_id = int(grid_gdf.iloc[idx]['grid_id'])
    geom = grid_gdf.iloc[idx].geometry
    g_minx, g_miny, g_maxx, g_maxy = geom.bounds

    # Pixel center: x = tx + (col+0.5)*dx, y = ty + (row+0.5)*dy
    # Find col/row ranges whose centers fall within [g_minx, g_maxx] x [g_miny, g_maxy]
    col_min = int(np.ceil((g_minx - tx) / dx - 0.5))
    col_max = int(np.floor((g_maxx - tx) / dx - 0.5))
    row_min = int(np.ceil((g_maxy - ty) / dy - 0.5))
    row_max = int(np.floor((g_miny - ty) / dy - 0.5))

    # Clip to raster bounds
    col_min = max(0, col_min)
    col_max = min(width - 1, col_max)
    row_min = max(0, row_min)
    row_max = min(height - 1, row_max)

    if col_min > col_max or row_min > row_max:
        results.append({
            'grid_id': grid_id,
            'n_total': 0,
            'may_valid_ratio': None,
            'nov_valid_ratio': None,
            'pair_valid_ratio': None,
            'may_own_mean': None,
            'nov_own_mean': None,
            'may_pair_mean': None,
            'nov_pair_mean': None,
            'own_difference': None,
            'paired_difference': None,
            'n_index_pair': 0
        })
        continue

    sl = (slice(row_min, row_max + 1), slice(col_min, col_max + 1))
    n_total = (row_max - row_min + 1) * (col_max - col_min + 1)

    # Valid pixel counts
    n_may_valid = int(np.sum(valid_may[sl]))
    n_nov_valid = int(np.sum(valid_nov[sl]))
    n_pair_valid = int(np.sum(valid_pair[sl]))

    may_valid_ratio = n_may_valid / n_total
    nov_valid_ratio = n_nov_valid / n_total
    pair_valid_ratio = n_pair_valid / n_total

    # Own means (each on its own valid+NDVI-valid support)
    own_may_vals = ndvi_may[sl][own_support_may[sl]]
    own_nov_vals = ndvi_nov[sl][own_support_nov[sl]]

    may_own_mean = float(np.mean(own_may_vals)) if len(own_may_vals) > 0 else None
    nov_own_mean = float(np.mean(own_nov_vals)) if len(own_nov_vals) > 0 else None

    # Pair means (both on common index support)
    n_index_pair = int(np.sum(pair_index_support[sl]))

    if n_index_pair > 0:
        pmask = pair_index_support[sl]
        may_pair_mean = float(np.mean(ndvi_may[sl][pmask]))
        nov_pair_mean = float(np.mean(ndvi_nov[sl][pmask]))
    else:
        may_pair_mean = None
        nov_pair_mean = None

    # Differences (Nov - May)
    own_difference = None
    if may_own_mean is not None and nov_own_mean is not None:
        own_difference = nov_own_mean - may_own_mean

    paired_difference = None
    if may_pair_mean is not None and nov_pair_mean is not None:
        paired_difference = nov_pair_mean - may_pair_mean

    results.append({
        'grid_id': grid_id,
        'n_total': int(n_total),
        'may_valid_ratio': may_valid_ratio,
        'nov_valid_ratio': nov_valid_ratio,
        'pair_valid_ratio': pair_valid_ratio,
        'may_own_mean': may_own_mean,
        'nov_own_mean': nov_own_mean,
        'may_pair_mean': may_pair_mean,
        'nov_pair_mean': nov_pair_mean,
        'own_difference': own_difference,
        'paired_difference': paired_difference,
        'n_index_pair': int(n_index_pair)
    })

# Build output GeoDataFrame
result_gdf = gpd.GeoDataFrame(
    results,
    geometry=grid_gdf.geometry,
    crs="EPSG:32650"
)

# Write to GeoPackage
os.makedirs("outputs", exist_ok=True)
result_gdf.to_file(output_path, driver="GPKG", layer="result")