import os
import geopandas as gpd
import shapely
from shapely.ops import unary_union

INPUT_PATHS = {
    15: "inputs/resource_000.gpkg",
    30: "inputs/resource_001.gpkg",
    45: "inputs/resource_002.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
ORDER = [15, 30, 45]


def dissolve_reach(path):
    """Load a reach GeoPackage, make geometries valid, reproject, and dissolve."""
    gdf = gpd.read_file(path)
    gdf = gdf.make_valid().to_crs(TARGET_CRS)
    dissolved_geom = unary_union(gdf.geometry)
    return dissolved_geom


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    dissolved = {}
    for minutes in ORDER:
        dissolved[minutes] = dissolve_reach(INPUT_PATHS[minutes])

    rows = []
    earlier_union = shapely.GeometryCollection([])

    for i, minutes in enumerate(ORDER):
        geom = dissolved[minutes]
        area_m2 = float(geom.area)

        if i == 0:
            new_vs_earlier_m2 = area_m2
            lost_vs_previous_m2 = 0.0
        else:
            new_vs_earlier_m2 = float(geom.difference(earlier_union).area)
            prev_geom = dissolved[ORDER[i - 1]]
            lost_vs_previous_m2 = float(prev_geom.difference(geom).area)

        rows.append({
            "minutes": int(minutes),
            "geometry": geom,
            "area_m2": area_m2,
            "new_vs_earlier_m2": new_vs_earlier_m2,
            "lost_vs_previous_m2": lost_vs_previous_m2,
        })

        earlier_union = unary_union([earlier_union, geom])

    result = gpd.GeoDataFrame(rows, crs=TARGET_CRS)
    result = result[["minutes", "geometry", "area_m2",
                     "new_vs_earlier_m2", "lost_vs_previous_m2"]]
    result = result.reset_index(drop=True)

    result.to_file(OUTPUT_PATH, driver="GPKG", layer="reach")


if __name__ == "__main__":
    main()