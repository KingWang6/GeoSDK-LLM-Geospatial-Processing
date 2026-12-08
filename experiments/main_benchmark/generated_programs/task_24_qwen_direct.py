import geopandas as gpd
import pandas as pd
import numpy as np

# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg")
bus_routes = gpd.read_file("inputs/resource_001.gpkg")
metro = gpd.read_file("inputs/resource_002.gpkg")

# Reproject to EPSG:32650 for metric calculations
crs = "EPSG:32650"
district = district.to_crs(crs)
bus_routes = bus_routes.to_crs(crs)
metro = metro.to_crs(crs)

# Union district geometries for clipping
district_union = district.geometry.unary_union

# Clip bus routes to district boundary
bus_clipped = gpd.clip(bus_routes, district_union)

# Calculate inside length in meters (handles MultiLineString by summing parts)
bus_clipped['inside_length_m'] = bus_clipped.geometry.length

# Buffer each clipped route by 400m for proximity analysis
bus_buffered = bus_clipped.copy()
bus_buffered['geometry'] = bus_clipped.geometry.buffer(400)

# Rename metro source_id to avoid column conflict in sjoin
metro_renamed = metro.rename(columns={'source_id': 'metro_source_id'})

# Spatial join: find metro stations intersecting the 400m buffer
joined = gpd.sjoin(
    metro_renamed,
    bus_buffered[['source_id', 'geometry']],
    predicate='intersects',
    how='inner'
)

# Count distinct metro source_ids per bus route source_id
if len(joined) > 0:
    near_counts = joined.groupby('source_id')['metro_source_id'].nunique()
else:
    near_counts = pd.Series(dtype='int64')

# Map counts back to bus_clipped; routes with no nearby metro get 0
bus_clipped['near_metro_count'] = bus_clipped['source_id'].map(near_counts).fillna(0).astype(int)

# Select only required fields and geometry
output = bus_clipped[['source_id', 'inside_length_m', 'near_metro_count', 'geometry']].copy()
output.crs = crs

# Write single-layer GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")