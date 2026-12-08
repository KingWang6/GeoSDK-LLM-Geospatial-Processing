import geopandas as gpd
import numpy as np
from shapely.geometry import LineString
import pandas as pd

# Load input metro stations
gdf = gpd.read_file("inputs/resource_000.gpkg")

# Reproject to EPSG:32650 for planar distance calculations
gdf = gdf.to_crs("EPSG:32650")

# Extract coordinates as numpy array
coords = np.array([[geom.x, geom.y] for geom in gdf.geometry])
n = len(coords)

# Get source_id values (original zero-based row numbers)
source_ids = gdf['source_id'].values

results = []

for i in range(n):
    # Compute Euclidean distances from point i to all points
    diffs = coords - coords[i]
    dists = np.sqrt((diffs ** 2).sum(axis=1))
    dists[i] = np.inf  # exclude self

    # Sort by (distance, source_id) for tie-breaking
    # np.lexsort: last key is primary
    order = np.lexsort((source_ids, dists))

    # Take top 3 nearest neighbors
    top_k = min(3, n - 1)
    top_indices = order[:top_k]

    for rank, j in enumerate(top_indices, 1):
        line = LineString([coords[i], coords[j]])
        results.append({
            'geometry': line,
            'from_id': int(source_ids[i]),
            'to_id': int(source_ids[j]),
            'rank': rank,
            'distance_m': float(dists[j])
        })

# Build output GeoDataFrame with only required fields
result_gdf = gpd.GeoDataFrame(
    results,
    columns=['geometry', 'from_id', 'to_id', 'rank', 'distance_m'],
    crs="EPSG:32650"
)

# Write to output GeoPackage
result_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="nearest_neighbors")