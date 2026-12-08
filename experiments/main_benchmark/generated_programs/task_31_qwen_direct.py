import numpy as np
import rasterio
import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union
import shapely
import os

os.makedirs("outputs", exist_ok=True)

# Load vector data
metro = gpd.read_file("inputs/resource_000.gpkg")
aoi = gpd.read_file("inputs/resource_001.gpkg")

# Set source_id as zero-based row number
metro = metro.reset_index(drop=True)
metro['source_id'] = metro.index.astype(int)

# Reproject to EPSG:32650
aoi_utm = aoi.to_crs("EPSG:32650")
metro_utm = metro.to_crs("EPSG:32650")

# Union AOI geometries
aoi_union = unary_union(aoi_utm.geometry)

# Filter metro points whose center is within AOI
metro_filtered = metro_utm[metro_utm.geometry.within(aoi_union)].copy()

# Create concentric rings 0-250m and 250-750m, clipped to AOI
rings_records = []
for _, row in metro_filtered.iterrows():
    pt = row.geometry
    sid = int(row['source_id'])

    buf250 = pt.buffer(250, quad_segs=16)
    buf750 = pt.buffer(750, quad_segs=16)

    ring1 = buf250.intersection(aoi_union)
    ring2 = buf750.difference(buf250).intersection(aoi_union)

    rings_records.append({'source_id': sid, 'ring_id': 1, 'geometry': ring1})
    rings_records.append({'source_id': sid, 'ring_id': 2, 'geometry': ring2})

rings_gdf = gpd.GeoDataFrame(rings_records, crs="EPSG:32650")

# Load rasters
img_may_ds = rasterio.open("inputs/resource_002.tif")
img_nov_ds = rasterio.open("inputs/resource_003.tif")
mask_ds = rasterio.open("inputs/resource_004.tif")
dsm_ds = rasterio.open("inputs/resource_005.tif")

# Read bands: B3=1, B4=2, B8=3
b4_may = img_may_ds.read(2).astype(np.float64)
b8_may = img_may_ds.read(3).astype(np.float64)
b4_nov = img_nov_ds.read(2).astype(np.float64)
b8_nov = img_nov_ds.read(3).astype(np.float64)
mask_data = mask_ds.read(1)

# Compute NDVI = (B8 - B4) / (B8 + B4), invalid when |denominator| <= 1e-6
def compute_ndvi(b4, b8):
    num = b8 - b4
    den = b8 + b4
    valid = np.abs(den) > 1e-6
    safe_den = np.where(valid, den, 1.0)
    ndvi = num / safe_den
    ndvi[~valid] = np.nan
    return ndvi, valid

ndvi_may, valid_may = compute_ndvi(b4_may, b8_may)
ndvi_nov, valid_nov = compute_ndvi(b4_nov, b8_nov)

# Combined validity: mask_pair == 1 AND both NDVI valid
valid_pair = (mask_data == 1) & valid_may & valid_nov

# Delta NDVI = Nov - May, only on valid pair pixels
delta_ndvi = ndvi_nov - ndvi_may
delta_ndvi[~valid_pair] = np.nan

# DSM data
dsm_data = dsm_ds.read(1).astype(np.float64)
dsm_nodata = dsm_ds.nodata
if dsm_nodata is not None:
    dsm_data[dsm_data == dsm_nodata] = np.nan

# Zonal statistics: pixel-center containment
def zonal_stats(raster_data, transform, geometry):
    if geometry is None or geometry.is_empty:
        return 0, None

    h, w = raster_data.shape
    cols = np.arange(w) + 0.5
    rows = np.arange(h) + 0.5

    # Pixel center coordinates using full affine
    xx = transform.a * cols[None, :] + transform.b * rows[:, None] + transform.c
    yy = transform.d * cols[None, :] + transform.e * rows[:, None] + transform.f

    pts = shapely.points(xx.ravel(), yy.ravel())
    inside = shapely.contains(geometry, pts).reshape(h, w)

    valid = inside & ~np.isnan(raster_data)
    count = int(np.sum(valid))

    if count == 0:
        return 0, None
    return count, float(np.mean(raster_data[valid]))

# Compute statistics for each ring
results = []
for _, row in rings_gdf.iterrows():
    geom = row.geometry
    sid = int(row['source_id'])
    rid = int(row['ring_id'])

    n_ndvi10, delta_mean = zonal_stats(delta_ndvi, img_may_ds.transform, geom)
    n_dsm30, elev_mean = zonal_stats(dsm_data, dsm_ds.transform, geom)

    results.append({
        'source_id': sid,
        'ring_id': rid,
        'n_ndvi10': n_ndvi10,
        'delta_ndvi_mean': delta_mean,
        'n_dsm30': n_dsm30,
        'elevation_mean': elev_mean
    })

# Build output GeoDataFrame with required fields only
output_gdf = gpd.GeoDataFrame(
    results,
    geometry=rings_gdf.geometry,
    crs="EPSG:32650"
)
output_gdf = output_gdf[['source_id', 'ring_id', 'n_ndvi10', 'delta_ndvi_mean',
                         'n_dsm30', 'elevation_mean', 'geometry']]

# Write single-layer GeoPackage
output_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")