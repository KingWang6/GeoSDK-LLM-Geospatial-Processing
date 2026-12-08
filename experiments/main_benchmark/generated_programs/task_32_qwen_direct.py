import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
import geopandas as gpd
from shapely.ops import unary_union

# --- Load vectors ---
aoi = gpd.read_file("inputs/resource_001.gpkg")
bus = gpd.read_file("inputs/resource_000.gpkg")

# Assign source_id as zero-based original row number
bus['source_id'] = range(len(bus))

# Reproject to EPSG:32650
aoi = aoi.to_crs("EPSG:32650")
bus = bus.to_crs("EPSG:32650")

# Clip bus routes to AOI
aoi_union = unary_union(aoi.geometry)
bus_clipped = gpd.clip(bus, aoi_union)

# Keep only source routes with non-zero length in AOI
bus_clipped = bus_clipped[bus_clipped.geometry.length > 0]

# Dissolve by source_id → one row per source route
bus_dissolved = bus_clipped.dissolve(by='source_id').reset_index()

# Build zones: buffer 50 m, clip to AOI
bus_zones = bus_dissolved.copy()
bus_zones['geometry'] = bus_zones.geometry.buffer(50)
bus_zones = gpd.clip(bus_zones, aoi_union)
bus_zones = bus_zones.reset_index(drop=True)

# --- Load rasters ---
img_may = rasterio.open("inputs/resource_002.tif")
img_nov = rasterio.open("inputs/resource_003.tif")
mask_pair_raster = rasterio.open("inputs/resource_004.tif")

may_data = img_may.read()   # (3, H, W) bands B3,B4,B8
nov_data = img_nov.read()
mask_data = mask_pair_raster.read(1)

B4_may = may_data[1].astype(np.float64)
B8_may = may_data[2].astype(np.float64)
B4_nov = nov_data[1].astype(np.float64)
B8_nov = nov_data[2].astype(np.float64)

# --- NoData handling ---
may_nodata = img_may.nodata
nov_nodata = img_nov.nodata
mask_nodata = mask_pair_raster.nodata

if may_nodata is not None:
    valid_may_bands = (B4_may != may_nodata) & (B8_may != may_nodata)
else:
    valid_may_bands = np.ones(B4_may.shape, dtype=bool)

if nov_nodata is not None:
    valid_nov_bands = (B4_nov != nov_nodata) & (B8_nov != nov_nodata)
else:
    valid_nov_bands = np.ones(B4_nov.shape, dtype=bool)

if mask_nodata is not None:
    valid_mask_band = (mask_data != mask_nodata)
else:
    valid_mask_band = np.ones(mask_data.shape, dtype=bool)

# --- NDVI validity (denominator abs > 1e-6) ---
denom_may = B8_may + B4_may
numer_may = B8_may - B4_may
valid_ndvi_may = valid_may_bands & (np.abs(denom_may) > 1e-6)

denom_nov = B8_nov + B4_nov
numer_nov = B8_nov - B4_nov
valid_ndvi_nov = valid_nov_bands & (np.abs(denom_nov) > 1e-6)

# --- Paired validity: both NDVI valid AND mask_pair == 1 ---
valid_delta = valid_ndvi_may & valid_ndvi_nov
valid_pair = valid_delta & (mask_data == 1) & valid_mask_band

# --- Compute delta_ndvi where valid ---
delta_ndvi = np.full(denom_may.shape, np.nan)
delta_ndvi[valid_delta] = (
    numer_nov[valid_delta] / denom_nov[valid_delta]
    - numer_may[valid_delta] / denom_may[valid_delta]
)

# --- Decrease flag: delta_ndvi <= -0.2 ---
decrease = valid_pair & (delta_ndvi <= -0.2)

# --- Zonal statistics per zone (pixel-center coverage) ---
transform = img_may.transform
height = img_may.height
width = img_may.width

n_pair_arr = np.zeros(len(bus_zones), dtype=np.int64)
n_decrease_arr = np.zeros(len(bus_zones), dtype=np.int64)

for i in range(len(bus_zones)):
    geom = bus_zones.iloc[i].geometry
    if geom is None or geom.is_empty:
        continue
    zone_mask = geometry_mask(
        [geom], out_shape=(height, width),
        transform=transform, invert=True
    )
    n_pair_arr[i] = int(np.sum(valid_pair & zone_mask))
    n_decrease_arr[i] = int(np.sum(decrease & zone_mask))

# --- Decrease ratio ---
decrease_ratio = np.where(
    n_pair_arr > 0,
    n_decrease_arr.astype(np.float64) / n_pair_arr.astype(np.float64),
    np.nan
)

# --- Build output: dissolved in-AOI line geometry + stats ---
output = bus_dissolved[['source_id', 'geometry']].copy()
output['n_pair'] = n_pair_arr
output['n_decrease'] = n_decrease_arr
output['decrease_ratio'] = decrease_ratio
output.crs = "EPSG:32650"

# Keep only required fields
output = output[['source_id', 'n_pair', 'n_decrease', 'decrease_ratio', 'geometry']]

# --- Write single-layer GeoPackage ---
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")