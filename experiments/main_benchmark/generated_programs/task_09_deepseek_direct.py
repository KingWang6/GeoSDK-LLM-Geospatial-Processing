import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon, GeometryCollection
from shapely.ops import unary_union

try:
    from shapely import make_valid
except ImportError:
    try:
        from shapely.validation import make_valid
    except ImportError:
        make_valid = None

TARGET_CRS = "EPSG:32650"
OUTPUT_PATH = "outputs/result.gpkg"

INPUT_PATHS = {
    "campus": "inputs/resource_000.gpkg",
    "green": "inputs/resource_001.gpkg",
    "water": "inputs/resource_002.gpkg",
    "bare": "inputs/resource_003.gpkg",
    "sports": "inputs/resource_004.gpkg",
}


def force_multipolygon(geom):
    if geom is None or geom.is_empty:
        return MultiPolygon([])

    if isinstance(geom, MultiPolygon):
        return geom

    if isinstance(geom, Polygon):
        return MultiPolygon([geom])

    if isinstance(geom, GeometryCollection) or hasattr(geom, "geoms"):
        polygons = []
        for part in geom.geoms:
            mp = force_multipolygon(part)
            if not mp.is_empty:
                polygons.extend(list(mp.geoms))
        if polygons:
            return MultiPolygon(polygons)
        return MultiPolygon([])

    return MultiPolygon([])


def load_geometries(path):
    gdf = gpd.read_file(path)
    if gdf.empty:
        return []

    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")

    gdf = gdf.to_crs(TARGET_CRS)

    geoms = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        if not geom.is_valid and make_valid is not None:
            try:
                geom = make_valid(geom)
            except Exception:
                pass
        geoms.append(geom)

    return geoms


def union_geometries(geoms):
    cleaned = []
    for geom in geoms:
        if geom is None or geom.is_empty:
            continue
        if not geom.is_valid and make_valid is not None:
            try:
                geom = make_valid(geom)
            except Exception:
                pass
        cleaned.append(geom)

    if not cleaned:
        return MultiPolygon([])

    try:
        result = unary_union(cleaned)
    except Exception:
        repaired = []
        for geom in cleaned:
            if make_valid is not None:
                try:
                    geom = make_valid(geom)
                except Exception:
                    pass
            repaired.append(geom)
        result = unary_union(repaired) if repaired else MultiPolygon([])

    return force_multipolygon(result)


def safe_intersection(a, b):
    if a is None or a.is_empty or b is None or b.is_empty:
        return MultiPolygon([])

    try:
        result = a.intersection(b)
    except Exception:
        if make_valid is not None:
            try:
                result = make_valid(a).intersection(make_valid(b))
            except Exception:
                return MultiPolygon([])
        else:
            return MultiPolygon([])

    return force_multipolygon(result)


def safe_difference(a, b):
    if a is None or a.is_empty:
        return MultiPolygon([])

    if b is None or b.is_empty:
        return force_multipolygon(a)

    try:
        result = a.difference(b)
    except Exception:
        if make_valid is not None:
            try:
                result = make_valid(a).difference(make_valid(b))
            except Exception:
                return MultiPolygon([])
        else:
            return MultiPolygon([])

    return force_multipolygon(result)


def main():
    campus_union = union_geometries(load_geometries(INPUT_PATHS["campus"]))
    campus_area = float(campus_union.area) if not campus_union.is_empty else 0.0

    class_specs = [
        ("green", INPUT_PATHS["green"]),
        ("water", INPUT_PATHS["water"]),
        ("bare", INPUT_PATHS["bare"]),
        ("sports", INPUT_PATHS["sports"]),
    ]

    rows = []
    output_geoms = []
    coverages = {}

    for category, path in class_specs:
        class_union = union_geometries(load_geometries(path))
        coverage = safe_intersection(class_union, campus_union)
        area_m2 = float(coverage.area) if not coverage.is_empty else 0.0
        ratio = (area_m2 / campus_area) if campus_area > 0.0 else 0.0

        coverages[category] = coverage
        rows.append({
            "category": category,
            "area_m2": area_m2,
            "campus_ratio": ratio,
        })
        output_geoms.append(coverage)

    four_class_union = union_geometries(list(coverages.values()))
    remaining = safe_difference(campus_union, four_class_union)
    remaining_area = float(remaining.area) if not remaining.is_empty else 0.0
    remaining_ratio = (remaining_area / campus_area) if campus_area > 0.0 else 0.0

    rows.append({
        "category": "remaining",
        "area_m2": remaining_area,
        "campus_ratio": remaining_ratio,
    })
    output_geoms.append(remaining)

    df = pd.DataFrame(rows, columns=["category", "area_m2", "campus_ratio"])
    gdf = gpd.GeoDataFrame(df, geometry=output_geoms, crs=TARGET_CRS)
    gdf = gdf[["category", "area_m2", "campus_ratio", "geometry"]]

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    gdf.to_file(
        OUTPUT_PATH,
        layer="result",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()