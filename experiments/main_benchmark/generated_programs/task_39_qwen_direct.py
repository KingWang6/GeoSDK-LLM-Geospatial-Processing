import math
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, LineString, MultiLineString
from shapely.ops import unary_union
import rasterio

# Load inputs
bus_routes = gpd.read_file("inputs/resource_000.gpkg")
aoi_nj = gpd.read_file("inputs/resource_002.gpkg")
dsm = rasterio.open("inputs/resource_001.tif")

# Reproject vectors to EPSG:32650
bus_routes_utm = bus_routes.to_crs("EPSG:32650")
aoi_nj_utm = aoi_nj.to_crs("EPSG:32650")

# AOI union for clipping
aoi_union = unary_union(aoi_nj_utm.geometry)

# DSM parameters
transform = dsm.transform
dsm_data = dsm.read(1)
dsm_nodata = dsm.nodata
dsm_height = dsm.height
dsm_width = dsm.width


def sample_dsm(x, y):
    """Return DSM value at the containing pixel, or None if outside/masked."""
    col_f = (x - transform.c) / transform.a
    row_f = (y - transform.f) / transform.e
    col = int(math.floor(col_f))
    row = int(math.floor(row_f))
    if 0 <= row < dsm_height and 0 <= col < dsm_width:
        val = dsm_data[row, col]
        if dsm_nodata is not None and val == dsm_nodata:
            return None
        if np.isnan(val):
            return None
        return float(val)
    return None


# Clip each bus route to AOI, collect parts with metadata
parts = []
for idx, row in bus_routes_utm.iterrows():
    source_id = int(row['source_id'])
    line = row.geometry
    if line is None or line.is_empty:
        continue

    clipped = line.intersection(aoi_union)
    if clipped.is_empty:
        continue

    # Extract LineString parts
    if isinstance(clipped, LineString):
        line_parts = [clipped]
    elif isinstance(clipped, MultiLineString):
        line_parts = list(clipped.geoms)
    elif hasattr(clipped, 'geoms'):
        line_parts = [g for g in clipped.geoms if isinstance(g, LineString) and g.length > 0]
    else:
        continue

    for part in line_parts:
        if part.is_empty or part.length <= 0:
            continue
        start_pt = Point(part.coords[0])
        original_chainage = line.project(start_pt)
        parts.append({
            'source_id': source_id,
            'geometry': part,
            'original_chainage': original_chainage,
            'original_order': idx,
            'start_x': part.coords[0][0],
            'start_y': part.coords[0][1],
            'end_x': part.coords[-1][0],
            'end_y': part.coords[-1][1],
        })

# Sort: directed start/end coords lexicographic, then original order, then original chainage
parts.sort(key=lambda p: (
    p['start_x'], p['start_y'],
    p['end_x'], p['end_y'],
    p['original_order'], p['original_chainage']
))

# Assign part_id from 0
for i, p in enumerate(parts):
    p['part_id'] = i

# Sample every 30 m along each part (include start and end; end not duplicated)
sample_records = []
for p in parts:
    part = p['geometry']
    total_length = part.length

    chainages = [0.0]
    c = 30.0
    while c < total_length - 1e-9:
        chainages.append(c)
        c += 30.0
    if abs(chainages[-1] - total_length) > 1e-9:
        chainages.append(total_length)

    for ch in chainages:
        pt = part.interpolate(ch)
        sample_records.append({
            'source_id': p['source_id'],
            'part_id': p['part_id'],
            'chainage_m': ch,
            'geometry': pt,
        })

gdf = gpd.GeoDataFrame(sample_records, crs="EPSG:32650")

# Sample DSM at each point
heights = []
for _, row in gdf.iterrows():
    x, y = row.geometry.x, row.geometry.y
    heights.append(sample_dsm(x, y))
gdf['height_m'] = heights

# Compute delta_height_m: current minus previous within same part; null at part start or if either is None
delta_heights = []
for i in range(len(gdf)):
    if i == 0:
        delta_heights.append(None)
    else:
        prev_part = gdf.iloc[i - 1]['part_id']
        curr_part = gdf.iloc[i]['part_id']
        if prev_part != curr_part:
            delta_heights.append(None)
        else:
            prev_h = gdf.iloc[i - 1]['height_m']
            curr_h = gdf.iloc[i]['height_m']
            if prev_h is None or curr_h is None:
                delta_heights.append(None)
            else:
                delta_heights.append(curr_h - prev_h)
gdf['delta_height_m'] = delta_heights

# Keep only required fields
gdf = gdf[['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m', 'geometry']]

# Write output
gdf.to_file("outputs/result.gpkg", driver="GPKG")