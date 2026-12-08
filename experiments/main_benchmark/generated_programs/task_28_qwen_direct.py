import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import box
import os

os.makedirs("outputs", exist_ok=True)

# Load AOI and reproject to EPSG:32650
aoi = gpd.read_file("inputs/resource_000.gpkg")
aoi = aoi.to_crs("EPSG:32650")

# Create 2x2 grid from union bounding box (north-to-south, west-to-east, IDs from 1)
minx, miny, maxx, maxy = aoi.total_bounds
cols, rows = 2, 2
col_w = (maxx - minx) / cols
row_h = (maxy - miny) / rows

grid_polys = []
grid_ids = []
for r in range(rows):
    for c in range(cols):
        gid = r * cols + c + 1
        top = maxy - r * row_h
        bottom = top - row_h
        left = minx + c * col_w
        right = left + col_w
        grid_polys.append(box(left, bottom, right, top))
        grid_ids.append(gid)

grid_gdf = gpd.GeoDataFrame({'grid_id': grid_ids}, geometry=grid_polys, crs="EPSG:32650")

# Load img_may and compute NDWI = (B3 - B8) / (B3 + B8)
with rasterio.open("inputs/resource_001.tif") as src:
    b3 = src.read(1).astype(np.float64)
    b4 = src.read(2).astype(np.float64)
    b8 = src.read(3).astype(np.float64)
    transform_img = src.transform
    nodata = src.nodata
    masks = src.read_masks()

valid_input = (masks[0] > 0) & (masks[1] > 0) & (masks[2] > 0)
if nodata is not None:
    valid_input &= (b3 != nodata) & (b4 != nodata) & (b8 != nodata)

denom = b3 + b8
numer = b3 - b8
ndwi_valid = valid_input & (np.abs(denom) > 1e-6)
ndwi = np.full(b3.shape, np.nan, dtype=np.float64)
ndwi[ndwi_valid] = numer[ndwi_valid] / denom[ndwi_valid]

# Load DSM
with rasterio.open("inputs/resource_002.tif") as src:
    dsm = src.read(1).astype(np.float64)
    transform_dsm = src.transform
    nodata_dsm = src.nodata
    mask_dsm = src.read_masks()

dsm_valid = mask_dsm[0] > 0
if nodata_dsm is not None:
    dsm_valid &= (dsm != nodata_dsm)
dsm_arr = np.full(dsm.shape, np.nan, dtype=np.float64)
dsm_arr[dsm_valid] = dsm[dsm_valid]

# Zonal statistics for rectangular zones using pixel-center coverage
def zonal_stats_rect(raster_arr, transform, zones_gdf):
    h, w = raster_arr.shape
    x_centers = transform[2] + (np.arange(w) + 0.5) * transform[0]
    y_centers = transform[4] + (np.arange(h) + 0.5) * transform[4]

    results = []
    for _, row in zones_gdf.iterrows():
        geom = row.geometry
        if geom.is_empty:
            results.append((0, None))
            continue

        minx_g, miny_g, maxx_g, maxy_g = geom.bounds

        mask_x = (x_centers >= minx_g) & (x_centers <= maxx_g)
        mask_y = (y_centers >= miny_g) & (y_centers <= maxy_g)
        mask_2d = np.outer(mask_y, mask_x)

        valid_vals = raster_arr[mask_2d & np.isfinite(raster_arr)]
        count = int(len(valid_vals))
        mean_val = float(np.mean(valid_vals)) if count > 0 else None
        results.append((count, mean_val))

    return results

# Compute zonal stats for NDWI (10m) and DSM (30m)
ndwi_stats = zonal_stats_rect(ndwi, transform_img, grid_gdf)
dsm_stats = zonal_stats_rect(dsm_arr, transform_dsm, grid_gdf)

# Build output
grid_gdf['n_ndwi10'] = [s[0] for s in ndwi_stats]
grid_gdf['ndwi_mean'] = [s[1] for s in ndwi_stats]
grid_gdf['n_dsm30'] = [s[0] for s in dsm_stats]
grid_gdf['elevation_mean'] = [s[1] for s in dsm_stats]

output = grid_gdf[['grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean', 'geometry']].copy()

# Write single-layer GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")