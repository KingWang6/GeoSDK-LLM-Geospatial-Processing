import os
import geopandas as gpd

# Input paths
district_path = "inputs/resource_000.gpkg"
metro_path = "inputs/resource_001.gpkg"
bus_path = "inputs/resource_002.gpkg"
output_path = "outputs/result.gpkg"

# Load data
district = gpd.read_file(district_path)
metro = gpd.read_file(metro_path)
bus = gpd.read_file(bus_path)

# Ensure a common CRS for spatial counting (use EPSG:4326 as supplied)
target_crs = "EPSG:4326"
for gdf in (district, metro, bus):
    if gdf.crs is None:
        gdf.set_crs(target_crs, inplace=True)
    elif gdf.crs.to_string() != target_crs:
        gdf.to_crs(target_crs, inplace=True)

# Keep only needed district columns
district = district[["source_id", "geometry"]].copy()

# Count metro records per district (boundary points included via intersects)
metro_join = gpd.sjoin(
    district, metro[["geometry"]], how="inner", predicate="intersects"
)
metro_counts = (
    metro_join.groupby("source_id")
    .size()
    .reset_index(name="metro_records")
)

# Count bus records and distinct bus xy_id per district
bus_join = gpd.sjoin(
    district, bus[["xy_id", "geometry"]], how="inner", predicate="intersects"
)
bus_records = (
    bus_join.groupby("source_id")
    .size()
    .reset_index(name="bus_records")
)
bus_unique_xy = (
    bus_join.groupby("source_id")["xy_id"]
    .nunique()
    .reset_index(name="bus_unique_xy")
)

# Merge counts back to district geometries
result = district.merge(metro_counts, on="source_id", how="left")
result = result.merge(bus_records, on="source_id", how="left")
result = result.merge(bus_unique_xy, on="source_id", how="left")

# Fill unmatched districts with zero and cast counts to integers
count_cols = ["metro_records", "bus_records", "bus_unique_xy"]
result[count_cols] = result[count_cols].fillna(0).astype("int64")

# Reproject district geometries to the required output CRS
result = result.to_crs("EPSG:32650")

# Enforce exact field order and drop any stray index
result = result[["source_id", "metro_records", "bus_records", "bus_unique_xy", "geometry"]]
result = result.reset_index(drop=True)

# Write output GeoPackage
os.makedirs(os.path.dirname(output_path), exist_ok=True)
result.to_file(output_path, driver="GPKG", layer="result")