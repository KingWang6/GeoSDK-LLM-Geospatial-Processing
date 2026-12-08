import os
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, GeometryCollection
from shapely.ops import unary_union
import geopandas as gpd

os.makedirs('outputs', exist_ok=True)

# Load DSM (30m, 340x340)
with rasterio.open('inputs/resource_003.tif') as src:
    dsm = src.read(1).astype(np.float64)
    dsm_transform = src.transform
    dsm_crs = src.crs
    dsm_nodata = src.nodata

# Load May image (10m, 1020x1020)
with rasterio.open('inputs/resource_000.tif') as src:
    may_b3 = src.read(1).astype(np.float64)
    may_b4 = src.read(2).astype(np.float64)
    may_b8 = src.read(3).astype(np.float64)
    may_nodata = src.nodata

# Load Nov image (10m, 1020x1020)
with rasterio.open('inputs/resource_001.tif') as src:
    nov_b3 = src.read(1).astype(np.float64)
    nov_b4 = src.read(2).astype(np.float64)
    nov_b8 = src.read(3).astype(np.float64)
    nov_nodata = src.nodata

# Load mask_pair (10m, 1020x1020)
with rasterio.open('inputs/resource_002.tif') as src:
    mask = src.read(1).astype(np.float64)
    mask_nodata = src.nodata

# --- Compute NDVI for May ---
denom_may = may_b8 + may_b4
ndvi_may = np.full_like(denom_may, np.nan)
valid_denom_may = np.abs(denom_may) > 1e-6
ndvi_may[valid_denom_may] = (may_b8[valid_denom_may] - may_b4[valid_denom_may]) / denom_may[valid_denom_may]

if may_nodata is not None:
    invalid_may = (may_b4 == may_nodata) | (may_b8 == may_nodata)
    ndvi_may[invalid_may] = np.nan

# --- Compute NDVI for Nov ---
denom_nov = nov_b8 + nov_b4
ndvi_nov = np.full_like(denom_nov, np.nan)
valid_denom_nov = np.abs(denom_nov) > 1e-6
ndvi_nov[valid_denom_nov] = (nov_b8[valid_denom_nov] - nov_b4[valid_denom_nov]) / denom_nov[valid_denom_nov]

if nov_nodata is not None:
    invalid_nov = (nov_b4 == nov_nodata) | (nov_b8 == nov_nodata)
    ndvi_nov[invalid_nov] = np.nan

# --- Mask validity ---
if mask_nodata is not None:
    mask_valid = (mask != mask_nodata) & (mask != 0)
else:
    mask_valid = mask != 0

# Combined: mask valid AND both NDVI finite
both_valid = mask_valid & np.isfinite(ndvi_may) & np.isfinite(ndvi_nov)

# --- Aggregate 10m to 30m blocks (3x3) ---
h10, w10 = ndvi_may.shape
factor = 3
h30, w30 = h10 // factor, w10 // factor

ndvi_may_blocks = ndvi_may.reshape(h30, factor, w30, factor)
ndvi_nov_blocks = ndvi_nov.reshape(h30, factor, w30, factor)
both_valid_blocks = both_valid.reshape(h30, factor, w30, factor)

valid_count = both_valid_blocks.sum(axis=(1, 3))  # (340, 340)

# Mask invalid pixels to NaN for mean computation
ndvi_may_masked = np.where(both_valid_blocks, ndvi_may_blocks, np.nan)
ndvi_nov_masked = np.where(both_valid_blocks, ndvi_nov_blocks, np.nan)

with np.errstate(invalid='ignore'):
    may_mean_blocks = np.nanmean(ndvi_may_masked, axis=(1, 3))
    nov_mean_blocks = np.nanmean(ndvi_nov_masked, axis=(1, 3))

# Invalidate blocks with fewer than 5 valid pixels
may_mean_blocks[valid_count < 5] = np.nan
nov_mean_blocks[valid_count < 5] = np.nan

# --- DSM elevation band classification ---
if dsm_nodata is not None:
    dsm_valid = (dsm != dsm_nodata) & np.isfinite(dsm)
else:
    dsm_valid = np.isfinite(dsm)

elev_band = np.zeros((h30, w30), dtype=np.int32)
elev_band[dsm_valid & (dsm < 50)] = 1
elev_band[dsm_valid & (dsm >= 50) & (dsm < 100)] = 2
elev_band[dsm_valid & (dsm >= 100) & (dsm < 150)] = 3
elev_band[dsm_valid & (dsm >= 150)] = 4

# --- Compute per-band statistics ---
records = []
for band in [1, 2, 3, 4]:
    band_mask = elev_band == band
    n_dsm = int(band_mask.sum())

    band_valid = band_mask & np.isfinite(may_mean_blocks) & np.isfinite(nov_mean_blocks)
    n_pair30 = int(band_valid.sum())

    if n_pair30 > 0:
        may_mean = float(np.mean(may_mean_blocks[band_valid]))
        nov_mean = float(np.mean(nov_mean_blocks[band_valid]))
        delta_mean = nov_mean - may_mean
    else:
        may_mean = None
        nov_mean = None
        delta_mean = None

    records.append({
        'elev_band': band,
        'n_dsm': n_dsm,
        'n_pair30': n_pair30,
        'may_ndvi_mean': may_mean,
        'nov_ndvi_mean': nov_mean,
        'delta_ndvi_mean': delta_mean
    })

# --- Create dissolved geometries per band ---
geometries = []
for band in [1, 2, 3, 4]:
    band_mask = (elev_band == band)
    if band_mask.sum() == 0:
        geometries.append(GeometryCollection())
    else:
        mask_uint8 = band_mask.astype(np.uint8)
        polys = []
        for geom, val in shapes(mask_uint8, mask=band_mask, transform=dsm_transform):
            if val == 1:
                polys.append(shape(geom))
        if polys:
            geometries.append(unary_union(polys))
        else:
            geometries.append(GeometryCollection())

# --- Build GeoDataFrame and write ---
gdf = gpd.GeoDataFrame(records, geometry=geometries, crs=dsm_crs)
gdf.to_file('outputs/result.gpkg', driver='GPKG', layer='result')