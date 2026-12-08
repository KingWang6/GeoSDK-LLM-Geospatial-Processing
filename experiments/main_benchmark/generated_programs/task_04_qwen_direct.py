import geopandas as gpd
from shapely.geometry import box
from shapely.ops import unary_union
import numpy as np
import pandas as pd

# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg")
metro = gpd.read_file("inputs/resource_001.gpkg")
bus_stops = gpd.read_file("inputs/resource_002.gpkg")

# Reproject to EPSG:32650
district = district.to_crs("EPSG:32650")
metro = metro.to_crs("EPSG:32650")
bus_stops = bus_stops.to_crs("EPSG:32650")

# Buffer bus stops by 300m and dissolve
bus_buffered = bus_stops.copy()
bus_buffered["geometry"] = bus_buffered.geometry.buffer(300)
bus_union = unary_union(bus_buffered.geometry)

# Buffer metro by 800m and dissolve
metro_buffered = metro.copy()
metro_buffered["geometry"] = metro_buffered.geometry.buffer(800)
metro_union = unary_union(metro_buffered.geometry)

# District geometry (union of all district polygons)
district_union = unary_union(district.geometry)

# Clip buffers to district
bus_clipped = bus_union.intersection(district_union)
metro_clipped = metro_union.intersection(district_union)

# Compute four mutually exclusive zones
both_geom = bus_clipped.intersection(metro_clipped)
bus_only_geom = bus_clipped.difference(metro_clipped)
metro_only_geom = metro_clipped.difference(bus_clipped)
neither_geom = district_union.difference(unary_union([bus_clipped, metro_clipped]))

# District area
district_area = district_union.area

# Build results
categories = ["bus_only", "metro_only", "both", "neither"]
geometries = [bus_only_geom, metro_only_geom, both_geom, neither_geom]

records = []
for cat, geom in zip(categories, geometries):
    if geom.is_empty:
        area = 0.0
    else:
        area = geom.area
    ratio = area / district_area if district_area > 0 else 0.0
    records.append({
        "category": cat,
        "area_m2": area,
        "district_ratio": ratio,
        "geometry": geom
    })

# Create GeoDataFrame
result_gdf = gpd.GeoDataFrame(records, crs="EPSG:32650")

# Write to GeoPackage
result_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")