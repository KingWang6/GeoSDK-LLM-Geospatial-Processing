import geopandas as gpd
import numpy as np
from shapely.ops import unary_union

# Load inputs
campus = gpd.read_file("inputs/resource_000.gpkg")
green = gpd.read_file("inputs/resource_001.gpkg")
sports = gpd.read_file("inputs/resource_003.gpkg")
water = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all to EPSG:32650 for planar calculations
crs = "EPSG:32650"
campus = campus.to_crs(crs)
green = green.to_crs(crs)
sports = sports.to_crs(crs)
water = water.to_crs(crs)

# Clip green to campus union to get "校内绿地"
campus_union = unary_union(campus.geometry)
green_clipped = gpd.GeoDataFrame(
    geometry=green.geometry.intersection(campus_union),
    crs=crs
)
green_clipped = green_clipped[~green_clipped.geometry.is_empty].reset_index(drop=True)

# Prepare water geometries and source_ids for distance computation
water_geoms = list(water.geometry)
water_ids = list(water['source_id'])

# Process each sports facility
results = []

for idx, row in sports.iterrows():
    sid = row['source_id']
    geom = row.geometry

    # 50m buffer
    buf = geom.buffer(50)

    # Deduplicated green area within buffer (intersect, union, area)
    green_in_buf = green_clipped[green_clipped.intersects(buf)]
    if len(green_in_buf) > 0:
        intersections = []
        for g in green_in_buf.geometry:
            inter = g.intersection(buf)
            if not inter.is_empty:
                intersections.append(inter)
        if intersections:
            union_geom = unary_union(intersections)
            green50_m2 = float(union_geom.area)
        else:
            green50_m2 = 0.0
    else:
        green50_m2 = 0.0

    # Nearest water body (ties broken by smallest source_id)
    best_id = None
    best_dist = float('inf')
    for w_geom, w_id in zip(water_geoms, water_ids):
        dist = geom.distance(w_geom)
        if dist < best_dist or (dist == best_dist and (best_id is None or w_id < best_id)):
            best_dist = dist
            best_id = w_id

    results.append({
        'source_id': sid,
        'green50_m2': green50_m2,
        'nearest_water_id': best_id,
        'water_dist_m': float(best_dist) if best_dist != float('inf') else None,
        'geometry': geom
    })

# Build output GeoDataFrame and write
output = gpd.GeoDataFrame(results, crs=crs)
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")