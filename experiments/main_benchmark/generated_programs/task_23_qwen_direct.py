import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.ops import unary_union

# Load input data
metro = gpd.read_file("inputs/resource_000.gpkg")
aoi_nj = gpd.read_file("inputs/resource_001.gpkg")
bus_stops = gpd.read_file("inputs/resource_002.gpkg")

# Reproject all to EPSG:32650 for metric distances
crs = "EPSG:32650"
metro = metro.to_crs(crs)
aoi_nj = aoi_nj.to_crs(crs)
bus_stops = bus_stops.to_crs(crs)

# Build AOI union geometry
aoi_union = unary_union(aoi_nj.geometry)

# Filter metro stations whose center (point) is within AOI
metro_in_aoi = metro[metro.geometry.intersects(aoi_union)].copy()

# Pre-compute which bus stops intersect AOI
bus_geom = bus_stops.geometry
bus_in_aoi = bus_geom.intersects(aoi_union)

# Process each metro station: build rings and count bus stops
results = []
for _, station in metro_in_aoi.iterrows():
    source_id = station['source_id']
    geom = station.geometry

    # Compute planar distances from all bus stops to this station
    distances = bus_geom.distance(geom)

    # Cumulative masks (boundary included via <=)
    mask_300 = (distances <= 300) & bus_in_aoi
    mask_600 = (distances <= 600) & bus_in_aoi

    # Record counts
    record_count_300 = int(mask_300.sum())
    record_count_600 = int(mask_600.sum())

    # Unique xy_id counts
    if record_count_300 > 0:
        unique_xy_300 = int(bus_stops.loc[mask_300, 'xy_id'].nunique())
    else:
        unique_xy_300 = 0

    if record_count_600 > 0:
        unique_xy_600 = int(bus_stops.loc[mask_600, 'xy_id'].nunique())
    else:
        unique_xy_600 = 0

    # Ring geometries
    buffer_300 = geom.buffer(300)
    buffer_600 = geom.buffer(600)
    ring1_geom = buffer_300
    ring2_geom = buffer_600.difference(buffer_300)

    # Ring 1: 0–300 m (inner)
    results.append({
        'source_id': source_id,
        'ring_id': 1,
        'inner_m': 0,
        'outer_m': 300,
        'record_count': record_count_300,
        'unique_xy_count': unique_xy_300,
        'geometry': ring1_geom
    })

    # Ring 2: 300–600 m (outer) via cumulative subtraction
    results.append({
        'source_id': source_id,
        'ring_id': 2,
        'inner_m': 300,
        'outer_m': 600,
        'record_count': record_count_600 - record_count_300,
        'unique_xy_count': unique_xy_600 - unique_xy_300,
        'geometry': ring2_geom
    })

# Assemble output GeoDataFrame
output = gpd.GeoDataFrame(results, crs=crs)
output = output[['source_id', 'ring_id', 'inner_m', 'outer_m',
                 'record_count', 'unique_xy_count', 'geometry']]

# Write single-layer GeoPackage
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")