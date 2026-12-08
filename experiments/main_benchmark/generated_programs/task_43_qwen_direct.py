import geopandas as gpd
import numpy as np

# Load input data
districts = gpd.read_file("inputs/resource_000.gpkg")
offices = gpd.read_file("inputs/resource_001.gpkg")

# Ensure CRS is EPSG:32651
if districts.crs is None:
    districts = districts.set_crs("EPSG:32651")
if offices.crs is None:
    offices = offices.set_crs("EPSG:32651")

# Calculate area for each district (planar, in m² since EPSG:32651 is projected)
districts["area_m2"] = districts.geometry.area

# Count offices intersecting each district using spatial join
# Use sjoin with intersects predicate (points on boundary are included)
joined = gpd.sjoin(offices, districts, predicate="intersects", how="inner")

# Count offices per district
office_counts = joined.groupby("index_right")["source_id"].count()

# Map counts back to districts
districts["office_count"] = districts.index.map(office_counts).fillna(0).astype(int)

# Select only required fields
result = districts[["source_id", "area_m2", "office_count"]].copy()

# Write output GeoPackage
result.to_file("outputs/result.gpkg", driver="GPKG", layer="result")