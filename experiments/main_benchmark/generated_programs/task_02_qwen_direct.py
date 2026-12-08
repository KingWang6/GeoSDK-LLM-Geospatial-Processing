import geopandas as gpd
import numpy as np
import pandas as pd

# Load inputs
metro = gpd.read_file("inputs/resource_000.gpkg")
bus_stops = gpd.read_file("inputs/resource_001.gpkg")

# Reproject to EPSG:32650 for planar distance calculations
metro = metro.to_crs("EPSG:32650")
bus_stops = bus_stops.to_crs("EPSG:32650")

# Extract coordinates as numpy arrays
metro_coords = np.array([[g.x, g.y] for g in metro.geometry])
bus_coords = np.array([[g.x, g.y] for g in bus_stops.geometry])

metro_ids = metro['source_id'].values
bus_ids = bus_stops['source_id'].values
bus_xy_ids = bus_stops['xy_id'].values

n_metro = len(metro_coords)
n_bus = len(bus_coords)

results = []

for i in range(n_metro):
    mc = metro_coords[i]
    dx = bus_coords[:, 0] - mc[0]
    dy = bus_coords[:, 1] - mc[1]
    dists = np.sqrt(dx * dx + dy * dy)

    # Count bus stop records within 500m (inclusive)
    within_500 = dists <= 500.0
    bus500_records = int(np.sum(within_500))

    # Count unique xy_id within 500m
    if bus500_records > 0:
        bus500_unique_xy = int(len(np.unique(bus_xy_ids[within_500])))
    else:
        bus500_unique_xy = 0

    # Nearest bus stop: minimum distance, tie-break by minimum source_id
    if n_bus > 0:
        min_dist = np.min(dists)
        # Use tolerance for floating-point tie detection
        nearest_mask = np.isclose(dists, min_dist, atol=1e-10, rtol=0)
        nearest_bus_id = int(np.min(bus_ids[nearest_mask]))
        nearest_bus_m = float(min_dist)
    else:
        nearest_bus_id = None
        nearest_bus_m = None

    results.append({
        'source_id': int(metro_ids[i]),
        'bus500_records': bus500_records,
        'bus500_unique_xy': bus500_unique_xy,
        'nearest_bus_id': nearest_bus_id,
        'nearest_bus_m': nearest_bus_m
    })

# Build output GeoDataFrame with metro point geometries
output = gpd.GeoDataFrame(
    results,
    geometry=metro.geometry.values,
    crs="EPSG:32650"
)

# Ensure only required fields are present
output = output[['source_id', 'bus500_records', 'bus500_unique_xy', 'nearest_bus_id', 'nearest_bus_m', 'geometry']]

# Write to GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")