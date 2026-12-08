import geopandas as gpd
import pandas as pd
import numpy as np

# Load inputs
campus_roads = gpd.read_file("inputs/resource_000.gpkg")
campus = gpd.read_file("inputs/resource_001.gpkg")
sports = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all to EPSG:32650 for planar measurements
campus_roads = campus_roads.to_crs("EPSG:32650")
campus = campus.to_crs("EPSG:32650")
sports = sports.to_crs("EPSG:32650")

# Clip roads to campus (union of all campus polygons), preserving rows
campus_union = campus.geometry.unary_union
roads_clipped = campus_roads.copy()
roads_clipped['geometry'] = roads_clipped.geometry.intersection(campus_union)

# Measure total length of each clipped road (inside_length_m)
roads_clipped['inside_length_m'] = roads_clipped.geometry.length

# Buffer all sports facilities by 100m and take union
sports_buffered = sports.geometry.buffer(100)
sports_buffer_union = sports_buffered.unary_union

# Calculate near_sport_length_m: length of clipped road within sports buffer union
roads_near_geom = roads_clipped.geometry.intersection(sports_buffer_union)
roads_clipped['near_sport_length_m'] = roads_near_geom.length

# Calculate near_ratio
roads_clipped['near_ratio'] = roads_clipped['near_sport_length_m'] / roads_clipped['inside_length_m']

# Filter out zero-length parts
roads_clipped = roads_clipped[roads_clipped['inside_length_m'] > 0].copy()

# Select only required fields
result = roads_clipped[['source_id', 'inside_length_m', 'near_sport_length_m', 'near_ratio', 'geometry']].copy()

# Ensure correct CRS
result = result.set_crs("EPSG:32650", allow_override=True)

# Write to single-layer GeoPackage
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")