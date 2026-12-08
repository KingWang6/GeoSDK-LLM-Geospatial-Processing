import numpy as np
import rasterio
import geopandas as gpd
from shapely.geometry import Point, LineString, MultiLineString, GeometryCollection
from shapely.ops import unary_union
import os

# Load inputs
bus_routes = gpd.read_file("inputs/resource_000.gpkg")
aoi_nj = gpd.read_file("inputs/resource_001.gpkg")

img_may = rasterio.open("inputs/resource_002.tif")
img_nov = rasterio.open("inputs/resource_003.tif")
mask_pair = rasterio.open("inputs/resource_004.tif")

# Reproject vectors to EPSG:32650
bus_routes = bus_routes.to_crs("EPSG:32650")
aoi_nj = aoi_nj.to_crs("EPSG:32650")

# source_id is zero-based row number
bus_routes['source_id'] = range(len(bus_routes))

# AOI union
aoi_union = unary_union(aoi_nj.geometry)

# Sample lines every 80m within AOI
results = []

for idx, row in bus_routes.iterrows():
    line = row.geometry
    source_id = int(row['source_id'])

    if line.is_empty:
        continue

    # Clip to AOI
    clipped = line.intersection(aoi_union)

    if clipped.is_empty:
        continue

    # Get parts (contiguous in-zone traversals)
    parts = []
    if isinstance(clipped, LineString):
        parts = [clipped]
    elif isinstance(clipped, MultiLineString):
        parts = list(clipped.geoms)
    elif isinstance(clipped, GeometryCollection):
        parts = [g for g in clipped.geoms if isinstance(g, LineString) and not g.is_empty and g.length > 0]
    else:
        continue

    # For each part, sample every 80m including endpoints
    part_samples = []
    for part_idx, part in enumerate(parts):
        if part.is_empty or part.length == 0:
            continue

        length = part.length
        samples = []

        # Start point (chainage 0)
        samples.append((0.0, part.interpolate(0)))

        # Intermediate points at 80m intervals
        d = 80.0
        while d < length - 1e-10:
            samples.append((d, part.interpolate(d)))
            d += 80.0

        # End point (if not duplicate of last sample)
        last_chainage = samples[-1][0]
        if length - last_chainage > 1e-10:
            samples.append((length, part.interpolate(length)))

        part_samples.append((part_idx, samples))

    # Sort parts by oriented endpoint tuples, then original part index
    def part_sort_key(item):
        part_idx, samples = item
        if not samples:
            return (float('inf'), float('inf'), float('inf'), float('inf'), part_idx)
        start = samples[0][1]
        end = samples[-1][1]
        return (start.x, start.y, end.x, end.y, part_idx)

    part_samples.sort(key=part_sort_key)

    # Assign part_id and collect results
    for part_id, (orig_part_idx, samples) in enumerate(part_samples):
        for chainage, point in samples:
            results.append({
                'source_id': source_id,
                'part_id': part_id,
                'chainage_m': chainage,
                'geometry': point
            })

# Create GeoDataFrame
if results:
    gdf = gpd.GeoDataFrame(results, crs="EPSG:32650")
else:
    gdf = gpd.GeoDataFrame(
        {'source_id': pd.Series(dtype='int64'), 'part_id': pd.Series(dtype='int64'),
         'chainage_m': pd.Series(dtype='float64'), 'geometry': gpd.GeoSeries([], crs="EPSG:32650")},
        crs="EPSG:32650"
    )

# Read raster data (bands: 1=B3, 2=B4, 3=B8)
may_b4 = img_may.read(2)
may_b8 = img_may.read(3)

nov_b4 = img_nov.read(2)
nov_b8 = img_nov.read(3)

mask_data = mask_pair.read(1)

# Get nodata values
may_nodata = img_may.nodata
nov_nodata = img_nov.nodata
mask_nodata = mask_pair.nodata

# Compute NDVI = (B8 - B4) / (B8 + B4)
def compute_ndvi(b4, b8, nodata=None):
    b4f = b4.astype(np.float64)
    b8f = b8.astype(np.float64)
    denom = b8f + b4f
    numer = b8f - b4f
    ndvi = np.full(denom.shape, np.nan, dtype=np.float64)
    valid = np.abs(denom) > 1e-6
    if nodata is not None:
        valid &= (b4f != nodata) & (b8f != nodata)
    ndvi[valid] = numer[valid] / denom[valid]
    return ndvi

ndvi_may = compute_ndvi(may_b4, may_b8, may_nodata)
ndvi_nov = compute_ndvi(nov_b4, nov_b8, nov_nodata)

# Sample at points using raster transform
transform = img_may.transform

def sample_at_points(data, points, transform):
    values = np.full(len(points), np.nan, dtype=np.float64)
    for i, pt in enumerate(points):
        col, row = ~transform * (pt.x, pt.y)
        r = int(np.floor(row))
        c = int(np.floor(col))
        if 0 <= r < data.shape[0] and 0 <= c < data.shape[1]:
            values[i] = data[r, c]
    return values

ndvi_may_vals = sample_at_points(ndvi_may, gdf.geometry, transform)
ndvi_nov_vals = sample_at_points(ndvi_nov, gdf.geometry, transform)
mask_vals = sample_at_points(mask_data.astype(np.float64), gdf.geometry, transform)

# Handle mask nodata if present
if mask_nodata is not None:
    mask_vals[mask_vals == mask_nodata] = np.nan

# Apply mask: only valid where mask == 1 (0 is valid marker meaning "not both dates valid")
ndvi_may_vals[mask_vals != 1] = np.nan
ndvi_nov_vals[mask_vals != 1] = np.nan

# Compute delta: only where both periods are valid
delta = np.full(len(gdf), np.nan, dtype=np.float64)
both_valid = ~np.isnan(ndvi_may_vals) & ~np.isnan(ndvi_nov_vals)
delta[both_valid] = ndvi_nov_vals[both_valid] - ndvi_may_vals[both_valid]

gdf['ndvi_may'] = ndvi_may_vals
gdf['ndvi_nov'] = ndvi_nov_vals
gdf['delta_ndvi'] = delta

# Select required fields only
gdf = gdf[['source_id', 'part_id', 'chainage_m', 'ndvi_may', 'ndvi_nov', 'delta_ndvi', 'geometry']]

# Write output GeoPackage
os.makedirs("outputs", exist_ok=True)
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")