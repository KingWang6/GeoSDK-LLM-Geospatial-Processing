import geopandas as gpd
import numpy as np
from shapely.geometry import Point

# Load inputs
streets = gpd.read_file("inputs/resource_000.gpkg")
offices = gpd.read_file("inputs/resource_001.gpkg")

# Ensure CRS
streets = streets.to_crs("EPSG:32651")
offices = offices.to_crs("EPSG:32651")

# Compute length for each street (planar, EPSG:32651)
streets["length_m"] = streets.geometry.length

# For each street, find nearest office by minimum distance from street geometry to office point
# Tie-break: smaller source_id

office_geoms = offices.geometry.values
office_ids = offices["source_id"].values

nearest_ids = []
nearest_distances = []

for street_geom in streets.geometry.values:
    # Compute distance from street geometry to each office point
    distances = np.array([street_geom.distance(pt) for pt in office_geoms])
    min_dist = distances.min()
    # Find all offices with minimum distance (handle ties)
    candidates = np.where(distances == min_dist)[0]
    # Pick the one with smallest source_id
    best_idx = candidates[np.argmin(office_ids[candidates])]
    nearest_ids.append(office_ids[best_idx])
    nearest_distances.append(min_dist)

streets["nearest_id"] = nearest_ids
streets["nearest_distance"] = nearest_distances

# Select only required fields
result = streets[["source_id", "length_m", "nearest_id", "nearest_distance"]].copy()

# Write output
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")