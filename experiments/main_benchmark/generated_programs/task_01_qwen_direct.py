import geopandas as gpd
import pandas as pd
import numpy as np

# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg")
metro = gpd.read_file("inputs/resource_001.gpkg")
bus_stops = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all layers to output CRS EPSG:32650
district = district.to_crs("EPSG:32650")
metro = metro.to_crs("EPSG:32650")
bus_stops = bus_stops.to_crs("EPSG:32650")

# Spatial join: metro points intersecting district polygons (boundary included)
metro_sjoin = gpd.sjoin(metro, district, predicate="intersects", how="inner")
metro_counts = metro_sjoin.groupby("index_right").size()

# Spatial join: bus points intersecting district polygons (boundary included)
bus_sjoin = gpd.sjoin(bus_stops, district, predicate="intersects", how="inner")
bus_counts = bus_sjoin.groupby("index_right").size()
bus_unique = bus_sjoin.groupby("index_right")["xy_id"].nunique()

# Build result with district geometry and source_id
result = district[["source_id", "geometry"]].copy()
result["metro_records"] = result.index.map(metro_counts).fillna(0).astype(int)
result["bus_records"] = result.index.map(bus_counts).fillna(0).astype(int)
result["bus_unique_xy"] = result.index.map(bus_unique).fillna(0).astype(int)

# Write single-layer GeoPackage
result.to_file("outputs/result.gpkg", driver="GPKG")