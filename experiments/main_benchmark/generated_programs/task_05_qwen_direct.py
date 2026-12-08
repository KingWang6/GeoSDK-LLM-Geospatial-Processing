import geopandas as gpd
import numpy as np
from shapely.ops import unary_union

# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg")
metro = gpd.read_file("inputs/resource_001.gpkg")
bus_routes = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all to EPSG:32650 for accurate metric calculations
district = district.to_crs("EPSG:32650")
metro = metro.to_crs("EPSG:32650")
bus_routes = bus_routes.to_crs("EPSG:32650")

# Clip bus routes to district polygon
district_union = unary_union(district.geometry)
clipped = gpd.clip(bus_routes, district_union)

# Keep only routes with non-zero length intersection (exclude point-only touches)
mask = clipped.geometry.apply(
    lambda g: g is not None and not g.is_empty and g.length > 0
)
clipped = clipped[mask].copy()

# Aggregate by source_id: total inside length and distinct metro count within 100m
records = []
for source_id, group in clipped.groupby("source_id"):
    # Union of all in-district segments for this route
    segment_union = unary_union(group.geometry)

    # Total length inside district (meters)
    inside_length_m = float(segment_union.length)

    # Buffer segments by 100m and count distinct metro stations intersecting
    buffer_geom = segment_union.buffer(100)
    near_metro_count = int(
        metro[metro.geometry.intersects(buffer_geom)].shape[0]
    )

    records.append({
        "source_id": int(source_id),
        "inside_length_m": inside_length_m,
        "near_metro_count": near_metro_count,
        "geometry": segment_union,
    })

# Build output GeoDataFrame with only required fields
output = gpd.GeoDataFrame(
    records,
    geometry="geometry",
    crs="EPSG:32650",
)

# Ensure column order matches spec
output = output[["source_id", "inside_length_m", "near_metro_count", "geometry"]]

# Write single-layer GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")