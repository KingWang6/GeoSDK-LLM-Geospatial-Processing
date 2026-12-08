import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
import geopandas as gpd

# Load the DEM
with rasterio.open("inputs/resource_000.tif") as src:
    data = src.read(1)
    mask = src.read_masks(1)
    transform = src.transform
    crs = src.crs

# Reclassify: elevation >= 1100 -> 1, other valid -> 0; NoData excluded
valid = mask.astype(bool)
classified = np.zeros_like(data, dtype=np.int32)
classified[valid & (data >= 1100)] = 1
classified[valid & (data < 1100)] = 0

# Polygonize with 4-connectivity, omitting masked (NoData) cells
geometries = []
values = []
for geom, val in shapes(classified, mask=valid, connectivity=4):
    geometries.append(shape(geom))
    values.append(int(val))

# Build GeoDataFrame
gdf = gpd.GeoDataFrame(
    {"elevation_class": values, "geometry": geometries},
    crs=crs,
)

# Dissolve per class to get one multipart polygon per elevation_class
gdf = gdf.dissolve(by="elevation_class", as_index=False)

# Compute pixel_count per class
pixel_counts = {}
for val in [0, 1]:
    pixel_counts[val] = int(np.sum(valid & (classified == val)))

# Area per pixel = abs(affine determinant) in coordinate square units
det = abs(transform.a * transform.e - transform.b * transform.d)

gdf["pixel_count"] = gdf["elevation_class"].map(pixel_counts).astype(int)
gdf["area_m2"] = gdf["pixel_count"] * det

# Keep only required fields
gdf = gdf[["elevation_class", "pixel_count", "area_m2", "geometry"]]

# Write single-layer GeoPackage
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")