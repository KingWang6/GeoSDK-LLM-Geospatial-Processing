import geopandas as gpd
from shapely.geometry import Point, LineString
from shapely.ops import unary_union
import numpy as np

# Load inputs
campus_roads = gpd.read_file("inputs/resource_000.gpkg")
campus = gpd.read_file("inputs/resource_001.gpkg")
sports = gpd.read_file("inputs/resource_002.gpkg")

# Reproject to EPSG:32650 for planar distance/length
campus_roads = campus_roads.to_crs("EPSG:32650")
campus = campus.to_crs("EPSG:32650")
sports = sports.to_crs("EPSG:32650")

# Compute zone union for clipping
zone_union = unary_union(campus.geometry)

# Step 1: Clip roads to campus and sample every 25m along each contiguous traversal
sampled = []
for idx, row in campus_roads.iterrows():
    line = row.geometry
    source_id = row['source_id']

    # Clip line to zone union
    clipped = line.intersection(zone_union)

    if clipped.is_empty:
        continue

    # Extract individual LineString segments
    segments = []
    if clipped.geom_type == 'LineString':
        segments = [clipped]
    elif clipped.geom_type == 'MultiLineString':
        segments = list(clipped.geoms)
    elif clipped.geom_type == 'GeometryCollection':
        for g in clipped.geoms:
            if g.geom_type == 'LineString':
                segments.append(g)
            elif g.geom_type == 'MultiLineString':
                segments.extend(g.geoms)

    # For each contiguous in-zone traversal, sample every 25m plus endpoints
    for seg in segments:
        seg_length = seg.length
        if seg_length == 0:
            continue

        start = seg.coords[0]
        end = seg.coords[-1]

        # Generate chainages: 0, 25, 50, ..., endpoint
        chainages = [0.0]
        d = 25.0
        while d < seg_length - 1e-10:
            chainages.append(d)
            d += 25.0
        # Add endpoint if not already present (avoid duplicate)
        if abs(chainages[-1] - seg_length) > 1e-10:
            chainages.append(seg_length)

        for ch in chainages:
            pt = seg.interpolate(ch)
            sampled.append({
                'source_id': source_id,
                'geometry': pt,
                'chainage_m': float(ch),
                'start_x': start[0],
                'start_y': start[1],
                'end_x': end[0],
                'end_y': end[1],
            })

gdf = gpd.GeoDataFrame(sampled, crs="EPSG:32650")

# Sort by source_id, then oriented endpoint tuple (start_x, start_y, end_x, end_y), then chainage
gdf = gdf.sort_values(
    ['source_id', 'start_x', 'start_y', 'end_x', 'end_y', 'chainage_m']
).reset_index(drop=True)

# Assign part_id sequentially per source_id (0-based)
part_ids = []
current_key = None
current_part = -1
for _, row in gdf.iterrows():
    key = (row['source_id'], row['start_x'], row['start_y'], row['end_x'], row['end_y'])
    if key != current_key:
        current_key = key
        current_part += 1
    part_ids.append(current_part)
gdf['part_id'] = part_ids

# Step 2: For each sample point, find nearest sports facility
# Tie-breaking: by distance, then by sport source_id (ascending)
results = []
for _, pt_row in gdf.iterrows():
    pt = pt_row.geometry
    best_dist = None
    best_id = None

    for _, sport_row in sports.iterrows():
        dist = pt.distance(sport_row.geometry)
        sid = sport_row['source_id']
        if best_dist is None or dist < best_dist or (dist == best_dist and sid < best_id):
            best_dist = dist
            best_id = sid

    results.append({
        'source_id': pt_row['source_id'],
        'part_id': pt_row['part_id'],
        'chainage_m': pt_row['chainage_m'],
        'sport_id': best_id,
        'distance_m': best_dist,
        'geometry': pt,
    })

output = gpd.GeoDataFrame(results, crs="EPSG:32650")

# Keep only required fields + geometry
output = output[['source_id', 'part_id', 'chainage_m', 'sport_id', 'distance_m', 'geometry']]

# Write single-layer GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")