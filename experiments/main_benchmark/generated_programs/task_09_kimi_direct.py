import os
import geopandas as gpd
from shapely import make_valid, unary_union
from shapely.geometry import Polygon, MultiPolygon

# Input paths mapped from the shared task context
INPUT_PATHS = {
    "campus": "inputs/resource_000.gpkg",
    "green": "inputs/resource_001.gpkg",
    "water": "inputs/resource_002.gpkg",
    "bare": "inputs/resource_003.gpkg",
    "sports": "inputs/resource_004.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def polygonal_parts(geom):
    """Keep only Polygon/MultiPolygon parts of a geometry; drop lines/points."""
    if geom is None or geom.is_empty:
        return Polygon()
    gt = geom.geom_type
    if gt in ("Polygon", "MultiPolygon"):
        return geom
    if gt == "GeometryCollection":
        parts = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if not parts:
            return Polygon()
        return unary_union(parts)
    return Polygon()


def load_and_prepare(path):
    """Read a GeoPackage, reproject to EPSG:32650, and make geometries valid/polygonal."""
    gdf = gpd.read_file(path, engine="pyogrio")
    gdf = gdf.to_crs(TARGET_CRS)
    gdf["geometry"] = gdf.geometry.apply(lambda g: polygonal_parts(make_valid(g)))
    return gdf


def union_within_campus(class_gdf, campus_union):
    """Return the polygonal union of a class clipped to the campus boundary."""
    if class_gdf.empty:
        return Polygon()
    class_union = unary_union(class_gdf.geometry.tolist())
    clipped = polygonal_parts(class_union.intersection(campus_union))
    return clipped


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load and prepare all inputs
    campus_gdf = load_and_prepare(INPUT_PATHS["campus"])
    green_gdf = load_and_prepare(INPUT_PATHS["green"])
    water_gdf = load_and_prepare(INPUT_PATHS["water"])
    bare_gdf = load_and_prepare(INPUT_PATHS["bare"])
    sports_gdf = load_and_prepare(INPUT_PATHS["sports"])

    # Campus boundary and total area
    campus_union = unary_union(campus_gdf.geometry.tolist())
    campus_union = polygonal_parts(campus_union)
    campus_area = float(campus_union.area)

    # Compute per-class deduplicated coverage within campus
    categories = ["green", "water", "bare", "sports"]
    class_gdfs = {
        "green": green_gdf,
        "water": water_gdf,
        "bare": bare_gdf,
        "sports": sports_gdf,
    }

    rows = []
    class_unions = []
    for cat in categories:
        geom = union_within_campus(class_gdfs[cat], campus_union)
        class_unions.append(geom)
        area = float(geom.area)
        ratio = area / campus_area if campus_area > 0 else None
        rows.append({
            "category": cat,
            "area_m2": area,
            "campus_ratio": ratio,
            "geometry": geom,
        })

    # Remaining area = campus minus union of the four class coverages
    all_classes_union = unary_union(class_unions)
    all_classes_union = polygonal_parts(all_classes_union)
    remaining_geom = polygonal_parts(campus_union.difference(all_classes_union))
    remaining_area = float(remaining_geom.area)
    remaining_ratio = remaining_area / campus_area if campus_area > 0 else None
    rows.append({
        "category": "remaining",
        "area_m2": remaining_area,
        "campus_ratio": remaining_ratio,
        "geometry": remaining_geom,
    })

    # Build output GeoDataFrame with only required fields
    out_gdf = gpd.GeoDataFrame(rows, columns=["category", "area_m2", "campus_ratio", "geometry"], crs=TARGET_CRS)

    # Write single-layer GeoPackage
    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()