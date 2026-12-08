import geopandas as gpd
from shapely.geometry import box
import numpy as np

# Load inputs
blocks = gpd.read_file("inputs/resource_000.gpkg")
parcels = gpd.read_file("inputs/resource_001.gpkg")

# Filter parcels to landuse=1
parcels_code1 = parcels[parcels["landuse"] == 1].copy()

# Spatial join: for each block, count intersecting code1 parcels
# Use sjoin to find all block-parcel intersections
joined = gpd.sjoin(blocks[["source_id", "geometry"]], parcels_code1[["source_id", "geometry"]], how="left", predicate="intersects")

# Count non-null parcel source_ids per block
code1_counts = joined.groupby("source_id")["source_id_right"].count().reset_index()
code1_counts.columns = ["source_id", "code1_count"]

# Ensure all blocks are represented (blocks with no intersecting parcels get 0)
blocks_base = blocks[["source_id", "geometry"]].copy()
blocks_base = blocks_base.merge(code1_counts, on="source_id", how="left")
blocks_base["code1_count"] = blocks_base["code1_count"].fillna(0).astype(int)

# Calculate block area (planar, EPSG:32616 is in meters)
blocks_base["block_area_m2"] = blocks_base.geometry.area

# Select only required fields
result = blocks_base[["source_id", "block_area_m2", "code1_count"]].copy()

# Write output
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")