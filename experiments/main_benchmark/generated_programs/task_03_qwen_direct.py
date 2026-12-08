import geopandas as gpd
import numpy as np
from shapely.ops import unary_union

# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg")
metro = gpd.read_file("inputs/resource_001.gpkg")

# Reproject to EPSG:32650
district = district.to_crs("EPSG:32650")
metro = metro.to_crs("EPSG:32650")

# Buffer metro points by 1000m (planar, in projected CRS units)
metro_buffered = metro.copy()
metro_buffered["geometry"] = metro_buffered.geometry.buffer(1000)

# Clip buffers to district union boundary
district_union = unary_union(district.geometry)
metro_clipped = metro_buffered.copy()
metro_clipped["geometry"] = metro_clipped.geometry.intersection(district_union)

# Calculate total area for each station's clipped buffer
metro_clipped["total_m2"] = metro_clipped.geometry.area

# Calculate overlap area: intersection with union of all other stations' clipped buffers
n = len(metro_clipped)
overlap_areas = np.zeros(n)
for i in range(n):
    others_union = unary_union(metro_clipped.geometry.drop(metro_clipped.index[i]))
    inter = metro_clipped.geometry.iloc[i].intersection(others_union)
    overlap_areas[i] = inter.area

metro_clipped["overlap_m2"] = overlap_areas
metro_clipped["exclusive_m2"] = metro_clipped["total_m2"] - metro_clipped["overlap_m2"]

# Select only required fields
result = metro_clipped[["source_id", "geometry", "total_m2", "overlap_m2", "exclusive_m2"]].copy()
result = result.set_crs("EPSG:32650")

# Write output GeoPackage
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")