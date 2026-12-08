import geopandas as gpd
import numpy as np
from shapely.geometry import LineString
import os

# Load inputs
north = gpd.read_file("inputs/resource_000.gpkg")
south = gpd.read_file("inputs/resource_001.gpkg")

# Add source_id based on row order (1-based)
north = north.reset_index(drop=True)
south = south.reset_index(drop=True)
north["source_id"] = np.arange(1, len(north) + 1)
south["source_id"] = np.arange(1, len(south) + 1)

# Compute length for each north road
north["length_m"] = north.geometry.length

# For each north road, find nearest south road
nearest_ids = []
nearest_distances = []

south_geoms = south.geometry.values
south_ids = south["source_id"].values

for geom in north.geometry.values:
    min_dist = np.inf
    best_id = None
    for i, sgeom in enumerate(south_geoms):
        d = geom.distance(sgeom)
        if d < min_dist or (d == min_dist and south_ids[i] < best_id):
            min_dist = d
            best_id = int(south_ids[i])
    nearest_ids.append(best_id)
    nearest_distances.append(min_dist)

north["nearest_id"] = nearest_ids
north["nearest_distance"] = nearest_distances

# Select only required fields
result = north[["source_id", "length_m", "nearest_id", "nearest_distance"]].copy()

# Ensure CRS
result = result.set_crs("EPSG:32649")

# Write output
os.makedirs("outputs", exist_ok=True)
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")