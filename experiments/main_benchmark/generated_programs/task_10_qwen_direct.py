import geopandas as gpd
import numpy as np
from shapely.ops import unary_union

# Load inputs
campus = gpd.read_file("inputs/resource_000.gpkg")
campus_roads = gpd.read_file("inputs/resource_002.gpkg")
green = gpd.read_file("inputs/resource_001.gpkg")

# Reproject to EPSG:32650
campus = campus.to_crs("EPSG:32650")
campus_roads = campus_roads.to_crs("EPSG:32650")
green = green.to_crs("EPSG:32650")

# Get campus union for clipping
campus_union = unary_union(campus.geometry)

# Clip roads to campus boundary
roads_clipped_geom = campus_roads.geometry.intersection(campus_union)
roads_clipped = gpd.GeoDataFrame(
    {"source_id": campus_roads["source_id"].values},
    geometry=roads_clipped_geom,
    crs="EPSG:32650"
)

# Keep only roads with non-empty geometry inside campus
roads_clipped = roads_clipped[~roads_clipped.geometry.is_empty].reset_index(drop=True)

# Clip green to campus boundary
green_clipped_geom = green.geometry.intersection(campus_union)
green_clipped = gpd.GeoDataFrame(
    geometry=green_clipped_geom,
    crs="EPSG:32650"
)

# Buffer green by 50m and union to avoid double-counting overlapping buffers
green_buffer_union = unary_union(green_clipped.geometry.buffer(50))

# Compute statistics for each road
near_green_m = []
outside_m = []
total_m = []
near_ratio = []

for geom in roads_clipped.geometry:
    near_geom = geom.intersection(green_buffer_union)
    near_len = near_geom.length if not near_geom.is_empty else 0.0

    outside_geom = geom.difference(green_buffer_union)
    outside_len = outside_geom.length if not outside_geom.is_empty else 0.0

    total_len = near_len + outside_len
    ratio = near_len / total_len if total_len > 0 else 0.0

    near_green_m.append(near_len)
    outside_m.append(outside_len)
    total_m.append(total_len)
    near_ratio.append(ratio)

roads_clipped["total_m"] = total_m
roads_clipped["near_green_m"] = near_green_m
roads_clipped["outside_m"] = outside_m
roads_clipped["near_ratio"] = near_ratio

# Select only required fields (extra_fields forbidden)
output = roads_clipped[["source_id", "total_m", "near_green_m", "outside_m", "near_ratio", "geometry"]]

# Write to GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG")