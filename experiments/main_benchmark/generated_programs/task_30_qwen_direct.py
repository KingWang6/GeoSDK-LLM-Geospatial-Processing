import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import box

# Load rasters
with rasterio.open("inputs/resource_001.tif") as src:
    b4_may = src.read(2).astype(np.float64)
    b8_may = src.read(3).astype(np.float64)
    transform = src.transform
    nodata_may = src.nodata

with rasterio.open("inputs/resource_002.tif") as src:
    b4_nov = src.read(2).astype(np.float64)
    b8_nov = src.read(3).astype(np.float64)
    nodata_nov = src.nodata

with rasterio.open("inputs/resource_003.tif") as src:
    mask_band = src.read(1).astype(np.float64)

# Compute NDVI: (B8 - B4) / (B8 + B4), invalid if |denom| <= 1e-6
def compute_ndvi(b4, b8, nodata=None):
    ndvi = np.full(b4.shape, np.nan)
    denom = b8 + b4
    valid = np.abs(denom) > 1e-6
    if nodata is not None:
        valid &= (b4 != nodata) & (b8 != nodata)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi

ndvi_may = compute_ndvi(b4_may, b8_may, nodata_may)
ndvi_nov = compute_ndvi(b4_nov, b8_nov, nodata_nov)

# Valid pair: both NDVI valid AND mask_pair == 1
valid_pair = (~np.isnan(ndvi_may)) & (~np.isnan(ndvi_nov)) & (mask_band == 1)

# Difference: Nov - May
ndvi_diff = ndvi_nov - ndvi_may

# Classification
decrease = valid_pair & (ndvi_diff <= -0.2)
increase = valid_pair & (ndvi_diff >= 0.2)
stable = valid_pair & (ndvi_diff > -0.2) & (ndvi_diff < 0.2)

# Load AOI and reproject to EPSG:32650
aoi = gpd.read_file("inputs/resource_000.gpkg")
aoi = aoi.to_crs("EPSG:32650")

# Get AOI bounding box
minx, miny, maxx, maxy = aoi.total_bounds

# Create 2x2 grid: north-to-south, west-to-east, IDs starting at 1
midx = (minx + maxx) / 2.0
midy = (miny + maxy) / 2.0

grid_cells = []
grid_ids = []
for row in range(2):  # row 0 = north, row 1 = south
    for col in range(2):  # col 0 = west, col 1 = east
        x0 = minx + col * (midx - minx)
        x1 = minx + (col + 1) * (midx - minx)
        y1 = maxy - row * (maxy - midy)
        y0 = maxy - (row + 1) * (maxy - midy)
        grid_cells.append(box(x0, y0, x1, y1))
        grid_ids.append(row * 2 + col + 1)

# Pixel center coordinates
height, width = ndvi_may.shape
a = transform.a
c = transform.c
e = transform.e
f = transform.f

px_x = a * (np.arange(width) + 0.5) + c  # shape (width,)
px_y = e * (np.arange(height) + 0.5) + f  # shape (height,)

# Assign each pixel to a grid cell based on center position
# col 0 if px_x < midx, col 1 if px_x >= midx
# row 0 (north) if px_y >= midy, row 1 (south) if px_y < midy
col_idx = np.where(px_x < midx, 0, 1)  # shape (width,)
row_idx = np.where(px_y >= midy, 0, 1)  # shape (height,)

# Build 2D grid assignment: grid_id = row*2 + col + 1
grid_assignment = row_idx[:, None] * 2 + col_idx[None, :] + 1

# Count per grid cell
results = []
for gid in range(1, 5):
    cell_mask = (grid_assignment == gid)
    n_pair = int(np.sum(valid_pair & cell_mask))
    n_dec = int(np.sum(decrease & cell_mask))
    n_stab = int(np.sum(stable & cell_mask))
    n_inc = int(np.sum(increase & cell_mask))
    results.append({
        'grid_id': gid,
        'n_pair': n_pair,
        'n_decrease': n_dec,
        'n_stable': n_stab,
        'n_increase': n_inc,
        'geometry': grid_cells[gid - 1]
    })

# Create GeoDataFrame and write
gdf = gpd.GeoDataFrame(results, crs="EPSG:32650")
gdf = gdf[['grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase', 'geometry']]
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")