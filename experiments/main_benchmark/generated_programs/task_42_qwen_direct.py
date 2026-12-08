import geopandas as gpd
import numpy as np
from shapely.geometry import Point
import os

# Load inputs
parcels = gpd.read_file("inputs/resource_000.gpkg")
blocks = gpd.read_file("inputs/resource_001.gpkg")

# Filter parcels where landuse == 0
parcels_filtered = parcels[parcels["landuse"] == 0].copy()

# Calculate parcel area in planar units (EPSG:32616)
parcels_filtered["parcel_area_m2"] = parcels_filtered.geometry.area

# For each parcel, find nearest block
# Compute distance from each parcel to each block
parcel_geoms = parcels_filtered.geometry.values
block_geoms = blocks.geometry.values
block_ids = blocks["source_id"].values

n_parcels = len(parcels_filtered)
n_blocks = len(blocks)

nearest_ids = np.full(n_parcels, -1, dtype=np.int64)
nearest_distances = np.full(n_parcels, np.nan, dtype=np.float64)

for i in range(n_parcels):
    p_geom = parcel_geoms[i]
    best_dist = np.inf
    best_id = None
    for j in range(n_blocks):
        b_geom = block_geoms[j]
        dist = p_geom.distance(b_geom)
        b_id = block_ids[j]
        if dist < best_dist or (dist == best_dist and (best_id is None or b_id < best_id)):
            best_dist = dist
            best_id = b_id
    nearest_ids[i] = best_id
    nearest_distances[i] = best_dist

parcels_filtered["nearest_id"] = nearest_ids
parcels_filtered["nearest_distance"] = nearest_distances

# Select only required fields
output = parcels_filtered[["source_id", "parcel_area_m2", "nearest_id", "nearest_distance", "geometry"]].copy()

# Ensure CRS
output = output.set_crs("EPSG:32616", allow_override=True)

# Write output
os.makedirs("outputs", exist_ok=True)
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")