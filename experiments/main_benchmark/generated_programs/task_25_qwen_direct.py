import geopandas as gpd
from shapely.ops import unary_union
import numpy as np

# Load inputs
reach15 = gpd.read_file("inputs/resource_000.gpkg")
reach30 = gpd.read_file("inputs/resource_001.gpkg")
reach45 = gpd.read_file("inputs/resource_002.gpkg")
bus_routes = gpd.read_file("inputs/resource_003.gpkg")

# Reproject to EPSG:32650 for planar distance/length calculations
target_crs = "EPSG:32650"
reach15 = reach15.to_crs(target_crs)
reach30 = reach30.to_crs(target_crs)
reach45 = reach45.to_crs(target_crs)
bus_routes = bus_routes.to_crs(target_crs)

# Dissolve each reach layer to get single union polygon
A15 = unary_union(reach15.geometry.values)
A30 = unary_union(reach30.geometry.values)
A45 = unary_union(reach45.geometry.values)

# Compute mutually exclusive zones
zone15 = A15
zone30 = A30.difference(A15)
zone45 = A45.difference(unary_union([A15, A30]))

# For each bus route and each exclusive zone, clip and compute length
results = []

for band_id, zone in [(15, zone15), (30, zone30), (45, zone45)]:
    if zone is None or zone.is_empty:
        continue
    for idx, row in bus_routes.iterrows():
        geom = row.geometry
        source_id = row['source_id']
        if geom is None or geom.is_empty:
            continue
        # Clip line to zone
        clipped = geom.intersection(zone)
        if clipped is None or clipped.is_empty:
            continue
        # Compute length in EPSG:32650 (meters)
        length = clipped.length
        if length > 0:
            results.append({
                'band_id': band_id,
                'source_id': source_id,
                'inside_length_m': float(length),
                'geometry': clipped
            })

# Create output GeoDataFrame
if results:
    gdf = gpd.GeoDataFrame(results, crs=target_crs)
else:
    gdf = gpd.GeoDataFrame(
        columns=['band_id', 'source_id', 'inside_length_m', 'geometry'],
        crs=target_crs
    )

# Write output as single-layer GeoPackage
gdf.to_file("outputs/result.gpkg", layer="result", driver="GPKG")