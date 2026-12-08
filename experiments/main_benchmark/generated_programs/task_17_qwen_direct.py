import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import rowcol
import geopandas as gpd
from shapely.geometry import Point, LineString, MultiLineString, GeometryCollection
from shapely.ops import unary_union
import os

# Load inputs
bus_routes = gpd.read_file("inputs/resource_000.gpkg")
metro = gpd.read_file("inputs/resource_001.gpkg")
aoi_nj = gpd.read_file("inputs/resource_002.gpkg")
dsm = rasterio.open("inputs/resource_003.tif")

# Add source_id (zero-based row number)
bus_routes['source_id'] = range(len(bus_routes))
metro['source_id'] = range(len(metro))

# Reproject to EPSG:32650 for distance/length calculations
crs_utm = "EPSG:32650"
metro_utm = metro.to_crs(crs_utm)
bus_routes_utm = bus_routes.to_crs(crs_utm)
aoi_utm = aoi_nj.to_crs(crs_utm)

# Filter metro stations whose center falls within NJ AOI
aoi_union = unary_union(aoi_utm.geometry)
metro_in_aoi = metro_utm[metro_utm.geometry.within(aoi_union)]

# Buffer metro by 400m, merge (dissolve), intersect with AOI
metro_buffer = metro_in_aoi.buffer(400)
metro_buffer_union = unary_union(metro_buffer.geometry)
zone = metro_buffer_union.intersection(aoi_union)

# Clip bus routes to zone
bus_clipped = gpd.clip(bus_routes_utm, zone)
bus_clipped = bus_clipped[~bus_clipped.geometry.is_empty].copy()

# --- Line sampling logic ---

def get_traversals(line_geom, zone_geom):
    """
    Clip line to zone preserving direction; split only at zone boundary crossings.
    Returns list of (LineString, original_part_idx, start_chainage_on_original_part).
    """
    if line_geom is None or line_geom.is_empty:
        return []

    if isinstance(line_geom, LineString):
        parts = [(line_geom, 0)]
    elif isinstance(line_geom, MultiLineString):
        parts = [(part, i) for i, part in enumerate(line_geom.geoms)]
    else:
        return []

    all_traversals = []
    for part, part_idx in parts:
        if part.is_empty or part.length == 0:
            continue
        clipped = part.intersection(zone_geom)
        if clipped.is_empty:
            continue

        if isinstance(clipped, LineString):
            if clipped.length > 0:
                start_chainage = part.project(Point(clipped.coords[0]))
                all_traversals.append((clipped, part_idx, start_chainage))
        elif isinstance(clipped, MultiLineString):
            for trav in clipped.geoms:
                if isinstance(trav, LineString) and trav.length > 0:
                    start_chainage = part.project(Point(trav.coords[0]))
                    all_traversals.append((trav, part_idx, start_chainage))
        elif isinstance(clipped, GeometryCollection):
            for g in clipped.geoms:
                if isinstance(g, LineString) and g.length > 0:
                    start_chainage = part.project(Point(g.coords[0]))
                    all_traversals.append((g, part_idx, start_chainage))

    return all_traversals


def sample_traversals(traversals, distance=50.0):
    """
    Sort traversals by (oriented endpoint tuple, original part idx, original chainage),
    assign part_id from 0, sample each at regular intervals plus endpoint.
    Returns list of (part_id, chainage_m, Point).
    """
    def sort_key(item):
        trav, part_idx, chainage = item
        start = trav.coords[0]
        end = trav.coords[-1]
        return (start, end, part_idx, chainage)

    traversals.sort(key=sort_key)

    samples = []
    for part_id, (trav, _, _) in enumerate(traversals):
        length = trav.length
        n_full = int(length // distance)
        chainages = [i * distance for i in range(n_full + 1)]
        # Add endpoint if not already at a sample point
        if chainages[-1] < length - 1e-10:
            chainages.append(length)

        for chainage in chainages:
            pt = trav.interpolate(chainage)
            samples.append((part_id, chainage, pt))

    return samples


# Process all bus routes
all_points = []
for idx, row in bus_clipped.iterrows():
    line_geom = row.geometry
    source_id = int(row['source_id'])

    if line_geom is None or line_geom.is_empty:
        continue

    traversals = get_traversals(line_geom, zone)
    samples = sample_traversals(traversals, distance=50.0)

    for part_id, chainage, pt in samples:
        all_points.append({
            'source_id': source_id,
            'part_id': part_id,
            'chainage_m': chainage,
            'geometry': pt
        })

# Create GeoDataFrame
if all_points:
    points_gdf = gpd.GeoDataFrame(all_points, crs=crs_utm)
else:
    points_gdf = gpd.GeoDataFrame(
        columns=['source_id', 'part_id', 'chainage_m', 'geometry'],
        crs=crs_utm
    )

# Sample DSM at each point
def sample_raster_at_points(raster, pts_gdf):
    transform = raster.transform
    band = raster.read(1)
    nodata = raster.nodata

    values = []
    for pt in pts_gdf.geometry:
        col, row = rowcol(transform, pt.x, pt.y)
        if 0 <= row < band.shape[0] and 0 <= col < band.shape[1]:
            val = band[row, col]
            if nodata is not None and val == nodata:
                values.append(None)
            elif not np.isfinite(val):
                values.append(None)
            else:
                values.append(float(val))
        else:
            values.append(None)
    return values

heights = sample_raster_at_points(dsm, points_gdf)
points_gdf['height_m'] = heights

# Sort by source_id, part_id, chainage_m for delta computation
points_gdf = points_gdf.sort_values(
    ['source_id', 'part_id', 'chainage_m']
).reset_index(drop=True)

# Compute delta_height_m: difference from previous point in same part;
# null for first point of a part or when adjacent value is invalid
delta_heights = []
for i in range(len(points_gdf)):
    curr_source = points_gdf.iloc[i]['source_id']
    curr_part = points_gdf.iloc[i]['part_id']
    curr_h = points_gdf.iloc[i]['height_m']

    if i == 0:
        delta_heights.append(None)
        continue

    prev_source = points_gdf.iloc[i - 1]['source_id']
    prev_part = points_gdf.iloc[i - 1]['part_id']
    prev_h = points_gdf.iloc[i - 1]['height_m']

    if curr_source != prev_source or curr_part != prev_part:
        delta_heights.append(None)
    elif prev_h is None or curr_h is None:
        delta_heights.append(None)
    else:
        delta_heights.append(curr_h - prev_h)

points_gdf['delta_height_m'] = delta_heights

# Select only required fields
output_gdf = points_gdf[
    ['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m', 'geometry']
].copy()

# Ensure output directory exists
os.makedirs("outputs", exist_ok=True)

# Write single-layer GeoPackage
output_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")

dsm.close()