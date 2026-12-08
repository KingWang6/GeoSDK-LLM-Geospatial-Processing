import os
import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import box, Point
from shapely.prepared import prep

os.makedirs("outputs", exist_ok=True)

# Load AOI and reproject to EPSG:32650
aoi = gpd.read_file("inputs/resource_000.gpkg")
aoi = aoi.to_crs("EPSG:32650")

# Load rasters
with rasterio.open("inputs/resource_001.tif") as src:
    may_data = src.read()
    transform = src.transform
    height = src.height
    width = src.width

with rasterio.open("inputs/resource_002.tif") as src:
    nov_data = src.read()

with rasterio.open("inputs/resource_003.tif") as src:
    mask_data = src.read(1)

# Compute NDVI: (B8 - B4) / (B8 + B4)
# Band order: B3=0, B4=1, B8=2
may_b4 = may_data[1].astype(np.float64)
may_b8 = may_data[2].astype(np.float64)
nov_b4 = nov_data[1].astype(np.float64)
nov_b8 = nov_data[2].astype(np.float64)

may_denom = may_b8 + may_b4
nov_denom = nov_b8 + nov_b4

may_ndvi = np.where(np.abs(may_denom) > 1e-6, (may_b8 - may_b4) / may_denom, np.nan)
nov_ndvi = np.where(np.abs(nov_denom) > 1e-6, (nov_b8 - nov_b4) / nov_denom, np.nan)

# Combined valid mask: mask_pair == 1 AND both NDVI valid
valid_mask = (mask_data == 1) & np.isfinite(may_ndvi) & np.isfinite(nov_ndvi)

# AOI bounding box in EPSG:32650
bounds = aoi.total_bounds  # [minx, miny, maxx, maxy]
minx, miny, maxx, maxy = bounds

cell_w = (maxx - minx) / 4.0
cell_h = (maxy - miny) / 4.0

# Pixel centers
x_centers = np.arange(width) * transform.a + transform.c + transform.a / 2.0
y_centers = np.arange(height) * transform.e + transform.f + transform.e / 2.0

# Prepare AOI geometry for point-in-polygon checks
aoi_union = aoi.dissolve()
aoi_geom = aoi_union.geometry.iloc[0]
aoi_prepared = prep(aoi_geom)

# Pre-compute AOI pixel mask (only for valid pixels to save time)
aoi_pixel_mask = np.zeros((height, width), dtype=bool)
valid_r, valid_c = np.where(valid_mask)
for r, c in zip(valid_r, valid_c):
    if aoi_prepared.covers(Point(x_centers[c], y_centers[r])):
        aoi_pixel_mask[r, c] = True

# Combined: valid AND within AOI
full_valid = valid_mask & aoi_pixel_mask

# Compute stats for each of the 16 grid cells
results = []
clipped_geoms = []

for row in range(4):  # north to south
    for col in range(4):  # west to east
        grid_id = row * 4 + col + 1
        x0 = minx + col * cell_w
        x1 = x0 + cell_w
        y_top = maxy - row * cell_h
        y_bot = y_top - cell_h

        grid_rect = box(x0, y_bot, x1, y_top)
        clipped = grid_rect.intersection(aoi_geom)
        clipped_geoms.append(clipped)

        # Grid mask: x in [x0, x1), y in (y_bot, y_top]
        col_mask = (x_centers >= x0) & (x_centers < x1)
        row_mask = (y_centers > y_bot) & (y_centers <= y_top)
        grid_mask = np.outer(row_mask, col_mask)

        combined = full_valid & grid_mask
        n_pair = int(np.sum(combined))

        if n_pair == 0:
            may_mean = None
            nov_mean = None
            delta_mean = None
        else:
            may_mean = float(np.sum(may_ndvi[combined]) / n_pair)
            nov_mean = float(np.sum(nov_ndvi[combined]) / n_pair)
            delta_mean = float(np.sum((nov_ndvi - may_ndvi)[combined]) / n_pair)

        results.append({
            'grid_id': grid_id,
            'n_pair': n_pair,
            'may_mean': may_mean,
            'nov_mean': nov_mean,
            'delta_mean': delta_mean
        })

# Create output GeoDataFrame with clipped geometries
output_gdf = gpd.GeoDataFrame(
    results,
    geometry=clipped_geoms,
    crs="EPSG:32650"
)

# Write single-layer GeoPackage
output_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")