import geopandas as gpd
import numpy as np

# Load inputs
green = gpd.read_file("inputs/resource_000.gpkg")
campus = gpd.read_file("inputs/resource_001.gpkg")
sports = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all to EPSG:32650 for planar measurements
green = green.to_crs("EPSG:32650")
campus = campus.to_crs("EPSG:32650")
sports = sports.to_crs("EPSG:32650")

# Spatial filter: keep green polygons that intersect campus
campus_union = campus.union_all()
green = green[green.geometry.intersects(campus_union)].copy()

# Clip green to campus
green = gpd.clip(green, campus)

# Measure area of clipped green polygons
green["green_area_m2"] = green.geometry.area

# Keep only those with intersection area > 0
green = green[green["green_area_m2"] > 0].copy()

# Buffer sports by 50 m and compute union
sports_buffer = sports.copy()
sports_buffer["geometry"] = sports_buffer.geometry.buffer(50)
sports_buffer_union = sports_buffer.union_all()

# Overlap area of each green with the 50 m sports buffer union
green["near_sport_area_m2"] = green.geometry.intersection(sports_buffer_union).area

# Nearest distance to original sports polygons (not buffered)
sports_geoms = sports.geometry.values
green["nearest_sport_m"] = green.geometry.apply(
    lambda g: min(g.distance(s) for s in sports_geoms) if not g.is_empty else None
)

# Ratio of near-sport overlap area to green area
green["near_ratio"] = green["near_sport_area_m2"] / green["green_area_m2"]

# Select only the required fields
result = green[["source_id", "green_area_m2", "near_sport_area_m2", "near_ratio", "nearest_sport_m", "geometry"]].copy()

# Write single-layer GeoPackage
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")