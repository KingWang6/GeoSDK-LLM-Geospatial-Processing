import geopandas as gpd
import pandas as pd
import numpy as np

# Load inputs
bus_stops = gpd.read_file("inputs/resource_000.gpkg")
reach15 = gpd.read_file("inputs/resource_001.gpkg")
reach30 = gpd.read_file("inputs/resource_002.gpkg")
reach45 = gpd.read_file("inputs/resource_003.gpkg")

# Reproject to output CRS EPSG:32650
crs_out = "EPSG:32650"
bus_stops = bus_stops.to_crs(crs_out)
reach15 = reach15.to_crs(crs_out)
reach30 = reach30.to_crs(crs_out)
reach45 = reach45.to_crs(crs_out)

# Dissolve each reach set into a single geometry
reach15_dissolved = reach15.dissolve()
reach30_dissolved = reach30.dissolve()
reach45_dissolved = reach45.dissolve()

# Helper: count bus records and unique xy positions intersecting a dissolved reach
def analyze_reach(reach_gdf, bus_gdf):
    """
    Spatial join bus stops against dissolved reach polygon.
    'intersects' includes boundary points.
    Dissolved geometry ensures no double-counting from overlapping polygons.
    """
    if reach_gdf.empty or reach_gdf.geometry.is_empty.all():
        return 0, 0, set()
    
    joined = gpd.sjoin(bus_gdf, reach_gdf, predicate='intersects', how='inner')
    bus_records = len(joined)
    bus_unique_xy = int(joined['xy_id'].nunique()) if bus_records > 0 else 0
    unique_xy_set = set(joined['xy_id'].unique()) if bus_records > 0 else set()
    return bus_records, bus_unique_xy, unique_xy_set

# Process in chronological order: 15, 30, 45
prev_xy_set = set()
results = []

for minutes, reach_dissolved in [(15, reach15_dissolved), (30, reach30_dissolved), (45, reach45_dissolved)]:
    bus_records, bus_unique_xy, current_xy_set = analyze_reach(reach_dissolved, bus_stops)
    new_unique_xy = len(current_xy_set - prev_xy_set)
    
    # Get the dissolved geometry
    geom = reach_dissolved.geometry.iloc[0] if not reach_dissolved.empty else None
    
    results.append({
        'minutes': minutes,
        'bus_records': bus_records,
        'bus_unique_xy': bus_unique_xy,
        'new_unique_xy': new_unique_xy,
        'geometry': geom
    })
    
    # Accumulate for next iteration
    prev_xy_set = prev_xy_set | current_xy_set

# Build output GeoDataFrame with exactly the required fields
output = gpd.GeoDataFrame(
    results,
    columns=['minutes', 'bus_records', 'bus_unique_xy', 'new_unique_xy', 'geometry'],
    crs=crs_out
)

# Write to GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")