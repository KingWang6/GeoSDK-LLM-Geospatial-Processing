import os
import geopandas as gpd

def main():
    # Input paths
    green_path = "inputs/resource_000.gpkg"
    campus_path = "inputs/resource_001.gpkg"
    sports_path = "inputs/resource_002.gpkg"
    output_path = "outputs/result.gpkg"

    target_crs = "EPSG:32650"
    buffer_distance = 50.0  # meters

    # Load inputs
    green = gpd.read_file(green_path)
    campus = gpd.read_file(campus_path)
    sports = gpd.read_file(sports_path)

    # Reproject to EPSG:32650 for planar area/distance calculations
    green = green.to_crs(target_crs)
    campus = campus.to_crs(target_crs)
    sports = sports.to_crs(target_crs)

    # Union of campus polygons
    campus_union = campus.geometry.unary_union

    # Keep only greens that intersect campus with intersection area > 0
    green["__intersection_area__"] = green.geometry.intersection(campus_union).area
    green = green[green["__intersection_area__"] > 0].copy()

    # Clip greens to campus
    green["geometry"] = green.geometry.intersection(campus_union)

    # Remove any empty geometries resulting from clip
    green = green[~green.geometry.is_empty].copy()

    # Calculate clipped green area
    green["green_area_m2"] = green.geometry.area

    # Union of 50m buffers around all sports facility polygons
    sports_buffer_union = sports.geometry.buffer(buffer_distance).unary_union

    # Intersection area between each green and the sports buffer union
    green["near_sport_area_m2"] = green.geometry.intersection(sports_buffer_union).area

    # Ratio of near-sport area to total green area
    green["near_ratio"] = green["near_sport_area_m2"] / green["green_area_m2"]

    # Distance to nearest sports facility polygon
    green["nearest_sport_m"] = green.geometry.apply(
        lambda geom: sports.geometry.distance(geom).min()
    )

    # Keep only required fields
    result = green[[
        "source_id",
        "green_area_m2",
        "near_sport_area_m2",
        "near_ratio",
        "nearest_sport_m",
        "geometry"
    ]].copy()

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Write single-layer GeoPackage in EPSG:32650
    result.to_file(output_path, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()