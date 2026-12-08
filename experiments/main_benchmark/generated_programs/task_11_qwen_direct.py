import os
import geopandas as gpd
import pandas as pd
import numpy as np

# Ensure output directory exists
os.makedirs("outputs", exist_ok=True)

# Load inputs
campus = gpd.read_file("inputs/resource_000.gpkg")
sports = gpd.read_file("inputs/resource_001.gpkg")

# Reproject to EPSG:32650
campus = campus.to_crs("EPSG:32650")
sports = sports.to_crs("EPSG:32650")

# Buffer each sports facility by 150 meters (planar)
sports_buffered = sports.copy()
sports_buffered["geometry"] = sports_buffered.geometry.buffer(150)

# Dissolve (union) all buffers into a single geometry
covered = sports_buffered.dissolve()

# Clip the dissolved buffer to campus boundary
covered_clipped = gpd.clip(covered, campus)

# Compute uncovered area: campus minus covered
campus_union = campus.geometry.union_all()
covered_union = covered_clipped.geometry.union_all()
uncovered_geom = campus_union.difference(covered_union)

# Create GeoDataFrame and explode into connected patches
uncovered_gdf = gpd.GeoDataFrame(geometry=[uncovered_geom], crs="EPSG:32650")
uncovered_gdf = uncovered_gdf.explode(index_parts=False)

# Remove empty geometries
uncovered_gdf = uncovered_gdf[~uncovered_gdf.geometry.is_empty].reset_index(drop=True)

# Sort by bounding box (minx, miny, maxx, maxy) then normalized WKB ascending
if len(uncovered_gdf) > 0:
    bounds_df = uncovered_gdf.geometry.bounds
    uncovered_gdf['_minx'] = bounds_df['minx']
    uncovered_gdf['_miny'] = bounds_df['miny']
    uncovered_gdf['_maxx'] = bounds_df['maxx']
    uncovered_gdf['_maxy'] = bounds_df['maxy']
    uncovered_gdf['_wkb'] = uncovered_gdf.geometry.apply(lambda g: g.wkb)
    uncovered_gdf = uncovered_gdf.sort_values(
        ['_minx', '_miny', '_maxx', '_maxy', '_wkb']
    ).reset_index(drop=True)
    uncovered_gdf = uncovered_gdf.drop(columns=['_minx', '_miny', '_maxx', '_maxy', '_wkb'])

# Assign patch_id starting from 1
uncovered_gdf['patch_id'] = range(1, len(uncovered_gdf) + 1)

# Compute patch areas
uncovered_gdf['patch_m2'] = uncovered_gdf.geometry.area

# Compute totals
uncovered_total_m2 = float(uncovered_gdf['patch_m2'].sum()) if len(uncovered_gdf) > 0 else 0.0
campus_m2 = float(campus_union.area)

# Set constant fields on each row
uncovered_gdf['uncovered_total_m2'] = uncovered_total_m2
uncovered_gdf['campus_m2'] = campus_m2

# Compute covered ratio
if campus_m2 > 0:
    covered_ratio = (campus_m2 - uncovered_total_m2) / campus_m2
else:
    covered_ratio = 0.0
uncovered_gdf['covered_ratio'] = covered_ratio

# Select required fields and write output
output = uncovered_gdf[['patch_id', 'patch_m2', 'uncovered_total_m2', 'campus_m2', 'covered_ratio', 'geometry']]
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result")