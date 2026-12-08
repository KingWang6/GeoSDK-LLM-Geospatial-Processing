import os
import geopandas as gpd
import shapely

# Ensure output directory exists and remove any previous result
os.makedirs("outputs", exist_ok=True)
output_path = "outputs/result.gpkg"
if os.path.exists(output_path):
    os.remove(output_path)

# Load registered vector inputs
campus = gpd.read_file("inputs/resource_000.gpkg")
sports = gpd.read_file("inputs/resource_001.gpkg")

# Reproject to EPSG:32650 for planar metre calculations
campus_32650 = campus.to_crs("EPSG:32650")
sports_32650 = sports.to_crs("EPSG:32650")

# Ensure valid geometries
campus_32650["geometry"] = campus_32650.geometry.make_valid()
sports_32650["geometry"] = sports_32650.geometry.make_valid()

# 150 m planar buffer around each sports facility
sports_buffered = sports_32650.copy()
sports_buffered["geometry"] = sports_32650.geometry.buffer(150.0)

# Dissolve all sports buffers
covered_dissolved = sports_buffered.geometry.unary_union

# Campus boundary as a single geometry
campus_boundary = campus_32650.geometry.unary_union

# Limit dissolved buffer to campus boundary
covered_within_campus = covered_dissolved.intersection(campus_boundary)

# Uncovered area within campus
uncovered = campus_boundary.difference(covered_within_campus)

# Extract connected polygonal patches
patches = []
if not uncovered.is_empty:
    for geom in shapely.get_parts(uncovered):
        if geom.geom_type == "Polygon":
            patches.append(geom)
        elif geom.geom_type == "MultiPolygon":
            patches.extend(geom.geoms)

# Build GeoDataFrame of patches
patches_gdf = gpd.GeoDataFrame(geometry=patches, crs="EPSG:32650")

# Compute sorting keys: bounding box and normalized WKB
bounds = patches_gdf.geometry.bounds
patches_gdf["minx"] = bounds["minx"]
patches_gdf["miny"] = bounds["miny"]
patches_gdf["maxx"] = bounds["maxx"]
patches_gdf["maxy"] = bounds["maxy"]
patches_gdf["norm_wkb"] = patches_gdf.geometry.apply(lambda g: shapely.normalize(g).wkb)

# Sort by bounding box then normalized WKB, and assign patch_id from 1
patches_gdf = patches_gdf.sort_values(
    by=["minx", "miny", "maxx", "maxy", "norm_wkb"]
).reset_index(drop=True)
patches_gdf["patch_id"] = range(1, len(patches_gdf) + 1)

# Calculate areas and coverage ratio
campus_m2 = campus_boundary.area
patches_gdf["patch_m2"] = patches_gdf.geometry.area
uncovered_total_m2 = patches_gdf["patch_m2"].sum()
covered_ratio = 1.0 - uncovered_total_m2 / campus_m2 if campus_m2 != 0 else float("nan")

patches_gdf["uncovered_total_m2"] = uncovered_total_m2
patches_gdf["campus_m2"] = campus_m2
patches_gdf["covered_ratio"] = covered_ratio

# Keep only required fields
result = patches_gdf[
    ["patch_id", "patch_m2", "uncovered_total_m2", "campus_m2", "covered_ratio", "geometry"]
]

# Write single-layer GeoPackage in EPSG:32650
result.to_file(output_path, driver="GPKG", layer="patches")