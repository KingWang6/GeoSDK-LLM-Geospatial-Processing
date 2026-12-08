import geopandas as gpd
from shapely.geometry import box
from shapely.ops import unary_union
import numpy as np

# Load inputs
campus = gpd.read_file("inputs/resource_000.gpkg")
sports = gpd.read_file("inputs/resource_001.gpkg")
green = gpd.read_file("inputs/resource_002.gpkg")

# Reproject to EPSG:32650 for area calculations
campus_proj = campus.to_crs("EPSG:32650")
sports_proj = sports.to_crs("EPSG:32650")
green_proj = green.to_crs("EPSG:32650")

# Get campus bounding box
bounds = campus_proj.total_bounds  # [minx, miny, maxx, maxy]
minx, miny, maxx, maxy = bounds

# Create 2x2 grid: north-to-south, west-to-east, IDs 1-4
# North row: y from midy to maxy; South row: y from miny to midy
midy = (miny + maxy) / 2.0
midx = (minx + maxx) / 2.0

# Grid cells: north-to-south, west-to-east
# Row 1 (north): grid_id 1 (west), grid_id 2 (east)
# Row 2 (south): grid_id 3 (west), grid_id 4 (east)
grid_cells = []
grid_ids = []

# North row
grid_cells.append(box(minx, midy, midx, maxy))
grid_ids.append(1)
grid_cells.append(box(midx, midy, maxx, maxy))
grid_ids.append(2)

# South row
grid_cells.append(box(minx, miny, midx, midy))
grid_ids.append(3)
grid_cells.append(box(midx, miny, maxx, midy))
grid_ids.append(4)

# Create grid GeoDataFrame
grid_gdf = gpd.GeoDataFrame(
    {"grid_id": grid_ids},
    geometry=grid_cells,
    crs="EPSG:32650"
)

# Compute union of sports and green
sports_union = unary_union(sports_proj.geometry.values)
green_union = unary_union(green_proj.geometry.values)

# Campus union for intersection
campus_union = unary_union(campus_proj.geometry.values)

# For each grid cell, intersect with campus, then compute areas
results = []
for i, row in grid_gdf.iterrows():
    cell_geom = row.geometry
    grid_id = row.grid_id

    # Intersect grid cell with campus
    campus_clip = cell_geom.intersection(campus_union)

    # Campus area
    campus_area = campus_clip.area if not campus_clip.is_empty else 0.0

    # Sport area: intersection of (grid cell ∩ campus) with sports union
    sport_clip = campus_clip.intersection(sports_union)
    sport_area = sport_clip.area if not sport_clip.is_empty else 0.0

    # Green area: intersection of (grid cell ∩ campus) with green union
    green_clip = campus_clip.intersection(green_union)
    green_area = green_clip.area if not green_clip.is_empty else 0.0

    results.append({
        "grid_id": grid_id,
        "campus_area_m2": campus_area,
        "sport_area_m2": sport_area,
        "green_area_m2": green_area,
        "geometry": campus_clip
    })

# Build output GeoDataFrame
output_gdf = gpd.GeoDataFrame(
    results,
    geometry="geometry",
    crs="EPSG:32650"
)

# Ensure only required fields
output_gdf = output_gdf[["grid_id", "campus_area_m2", "sport_area_m2", "green_area_m2", "geometry"]]

# Write to GeoPackage
output_gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")