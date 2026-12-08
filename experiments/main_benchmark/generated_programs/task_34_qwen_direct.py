import os
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, MultiPolygon, Polygon
import geopandas as gpd

# Load rasters
with rasterio.open("inputs/resource_000.tif") as src:
    b3_may = src.read(1).astype(np.float64)
    b8_may = src.read(3).astype(np.float64)
    transform = src.transform
    crs = src.crs

with rasterio.open("inputs/resource_001.tif") as src:
    b3_nov = src.read(1).astype(np.float64)
    b8_nov = src.read(3).astype(np.float64)

with rasterio.open("inputs/resource_002.tif") as src:
    mask = src.read(1).astype(np.float64)

# NDWI = (B3 - B8) / (B3 + B8)
den_may = b3_may + b8_may
den_nov = b3_nov + b8_nov

valid_den_may = np.abs(den_may) > 1e-6
valid_den_nov = np.abs(den_nov) > 1e-6

with np.errstate(divide='ignore', invalid='ignore'):
    ndwi_may = (b3_may - b8_may) / den_may
    ndwi_nov = (b3_nov - b8_nov) / den_nov

# Valid: mask_pair==1, denominator valid, NDWI finite
valid_may = (mask == 1) & valid_den_may & np.isfinite(ndwi_may)
valid_nov = (mask == 1) & valid_den_nov & np.isfinite(ndwi_nov)

# Common valid area (both NDWI jointly valid)
common_valid = valid_may & valid_nov

# Water candidates: NDWI > 0.1 within common valid
water_may = common_valid & (ndwi_may > 0.1)
water_nov = common_valid & (ndwi_nov > 0.1)

# Categories
gain = water_nov & ~water_may
loss = water_may & ~water_nov
persistent = water_may & water_nov

# Pixel area from affine determinant
pixel_area = abs(transform.a * transform.d)  # |10 * (-10)| = 100 m²


def mask_to_geometry(mask_array):
    """Convert boolean mask to a single (possibly multi-part) polygon."""
    if not np.any(mask_array):
        return Polygon()
    mask_uint8 = mask_array.astype(np.uint8)
    polys = []
    for geom, val in shapes(mask_uint8, mask=mask_array, connectivity=4, transform=transform):
        if val == 1:
            polys.append(shape(geom))
    if not polys:
        return Polygon()
    if len(polys) == 1:
        return polys[0]
    return MultiPolygon(polys)


geom_gain = mask_to_geometry(gain)
geom_loss = mask_to_geometry(loss)
geom_persistent = mask_to_geometry(persistent)

# Build output GeoDataFrame
records = [
    {
        "category": "gain",
        "pixel_count": int(np.sum(gain)),
        "area_m2": float(np.sum(gain) * pixel_area),
        "geometry": geom_gain,
    },
    {
        "category": "loss",
        "pixel_count": int(np.sum(loss)),
        "area_m2": float(np.sum(loss) * pixel_area),
        "geometry": geom_loss,
    },
    {
        "category": "persistent",
        "pixel_count": int(np.sum(persistent)),
        "area_m2": float(np.sum(persistent) * pixel_area),
        "geometry": geom_persistent,
    },
]

gdf = gpd.GeoDataFrame(records, crs=crs)

os.makedirs("outputs", exist_ok=True)
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")