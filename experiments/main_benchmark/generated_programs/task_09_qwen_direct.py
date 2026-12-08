import geopandas as gpd
from shapely.geometry import box
from shapely.ops import unary_union
import numpy as np

# Load input layers
campus = gpd.read_file("inputs/resource_000.gpkg")
green = gpd.read_file("inputs/resource_001.gpkg")
water = gpd.read_file("inputs/resource_002.gpkg")
bare = gpd.read_file("inputs/resource_003.gpkg")
sports = gpd.read_file("inputs/resource_004.gpkg")

# Reproject all to EPSG:32650
campus = campus.to_crs("EPSG:32650")
green = green.to_crs("EPSG:32650")
water = water.to_crs("EPSG:32650")
bare = bare.to_crs("EPSG:32650")
sports = sports.to_crs("EPSG:32650")

# Campus geometry (dissolve to single geometry for area reference)
campus_geom = unary_union(campus.geometry)
campus_area = campus_geom.area

# Process each category: clip to campus, dissolve, measure area
categories = {
    "green": green,
    "water": water,
    "bare": bare,
    "sports": sports,
}

results = []
all_clipped_geoms = []

for cat_name, layer in categories.items():
    # Clip to campus
    clipped = gpd.clip(layer, campus)
    # Dissolve all clipped geometries into one
    if len(clipped) > 0:
        dissolved = unary_union(clipped.geometry)
    else:
        from shapely.geometry import Polygon
        dissolved = Polygon()
    
    all_clipped_geoms.append(dissolved)
    area = dissolved.area if not dissolved.is_empty else 0.0
    ratio = area / campus_area if campus_area > 0 else 0.0
    results.append({
        "category": cat_name,
        "geometry": dissolved,
        "area_m2": area,
        "campus_ratio": ratio,
    })

# Remaining = campus minus union of all four categories
union_all = unary_union(all_clipped_geoms)
remaining_geom = campus_geom.difference(union_all)
remaining_area = remaining_geom.area if not remaining_geom.is_empty else 0.0
remaining_ratio = remaining_area / campus_area if campus_area > 0 else 0.0

results.append({
    "category": "remaining",
    "geometry": remaining_geom,
    "area_m2": remaining_area,
    "campus_ratio": remaining_ratio,
})

# Build output GeoDataFrame
gdf = gpd.GeoDataFrame(
    results,
    geometry="geometry",
    crs="EPSG:32650",
)

# Select only required fields
gdf = gdf[["category", "area_m2", "campus_ratio", "geometry"]]

# Write to GeoPackage
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")