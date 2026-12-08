import os
import geopandas as gpd
from shapely.geometry import Polygon
from shapely.ops import unary_union

TARGET_CRS = "EPSG:32650"
OUTPUT_PATH = "outputs/result.gpkg"

def load_and_project(path, crs=TARGET_CRS):
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)
    return gdf.to_crs(crs)

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    campus = load_and_project("inputs/resource_000.gpkg")
    sports = load_and_project("inputs/resource_001.gpkg")
    green = load_and_project("inputs/resource_002.gpkg")

    campus_union = unary_union(campus.geometry)
    sports_union = unary_union(sports.geometry)
    green_union = unary_union(green.geometry)

    minx, miny, maxx, maxy = campus_union.bounds
    cell_w = (maxx - minx) / 2.0
    cell_h = (maxy - miny) / 2.0

    rows = []
    for row in range(2):
        y_top = maxy - row * cell_h
        y_bottom = maxy - (row + 1) * cell_h
        for col in range(2):
            x_left = minx + col * cell_w
            x_right = minx + (col + 1) * cell_w
            grid_id = row * 2 + col + 1

            cell = Polygon([
                (x_left, y_top),
                (x_right, y_top),
                (x_right, y_bottom),
                (x_left, y_bottom),
                (x_left, y_top),
            ])

            campus_part = cell.intersection(campus_union)
            campus_area = campus_part.area
            sport_area = campus_part.intersection(sports_union).area
            green_area = campus_part.intersection(green_union).area

            rows.append({
                "grid_id": grid_id,
                "campus_area_m2": campus_area,
                "sport_area_m2": sport_area,
                "green_area_m2": green_area,
                "geometry": campus_part,
            })

    result = gpd.GeoDataFrame(rows, crs=TARGET_CRS)
    result = result[["grid_id", "campus_area_m2", "sport_area_m2", "green_area_m2", "geometry"]]

    result.to_file(OUTPUT_PATH, driver="GPKG", layer="result")

if __name__ == "__main__":
    main()