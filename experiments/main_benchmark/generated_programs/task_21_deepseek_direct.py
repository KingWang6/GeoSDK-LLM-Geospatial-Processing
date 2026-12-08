import os
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
from shapely.ops import unary_union

TARGET_CRS = "EPSG:32650"


def clean_geom(geom):
    if geom is None or geom.is_empty:
        return geom
    if not geom.is_valid:
        try:
            if hasattr(shapely, "make_valid"):
                geom = shapely.make_valid(geom)
            else:
                geom = geom.buffer(0)
        except Exception:
            geom = geom.buffer(0)
    return geom


def union_all(geoms):
    geoms = [
        clean_geom(g)
        for g in geoms
        if g is not None and not g.is_empty
    ]
    if not geoms:
        return None
    if hasattr(shapely, "union_all"):
        return shapely.union_all(geoms)
    return unary_union(geoms)


def extract_polygons(geom):
    if geom is None or geom.is_empty:
        return geom

    geom = clean_geom(geom)
    if geom is None or geom.is_empty:
        return geom

    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom

    polygons = []

    def collect(g):
        if g is None or g.is_empty:
            return
        if g.geom_type == "Polygon":
            polygons.append(g)
        elif g.geom_type == "MultiPolygon":
            polygons.extend(list(g.geoms))
        elif hasattr(g, "geoms"):
            for part in g.geoms:
                collect(part)

    collect(geom)

    if not polygons:
        return None
    if len(polygons) == 1:
        return polygons[0]
    return union_all(polygons)


def polygonal_clean(geom):
    geom = clean_geom(geom)
    return extract_polygons(geom)


def main():
    green = gpd.read_file("inputs/green.gpkg")
    campus = gpd.read_file("inputs/campus.gpkg")
    sports = gpd.read_file("inputs/sports.gpkg")

    if green.crs is None:
        green = green.set_crs("EPSG:4326")
    if campus.crs is None:
        campus = campus.set_crs("EPSG:4326")
    if sports.crs is None:
        sports = sports.set_crs("EPSG:4326")

    green_m = green.to_crs(TARGET_CRS)
    campus_m = campus.to_crs(TARGET_CRS)
    sports_m = sports.to_crs(TARGET_CRS)

    campus_geoms = [polygonal_clean(g) for g in campus_m.geometry]
    campus_union = union_all([g for g in campus_geoms if g is not None])

    sports_geoms = [polygonal_clean(g) for g in sports_m.geometry]
    sports_union = union_all([g for g in sports_geoms if g is not None])

    if sports_union is not None and not sports_union.is_empty:
        sports_buffer = sports_union.buffer(50.0)
    else:
        sports_buffer = None

    if "source_id" in green.columns:
        source_ids = green["source_id"].tolist()
    else:
        source_ids = list(range(len(green)))

    rows = []
    geometries = []

    for row_idx, (geom, source_id) in enumerate(zip(green_m.geometry, source_ids)):
        g = polygonal_clean(geom)
        if g is None or g.is_empty:
            continue

        if campus_union is None or campus_union.is_empty:
            continue

        clipped = g.intersection(campus_union)
        clipped = extract_polygons(clipped)

        if clipped is None or clipped.is_empty:
            continue

        green_area = float(clipped.area)
        if green_area <= 0.0:
            continue

        if sports_buffer is not None and not sports_buffer.is_empty:
            near_geom = clipped.intersection(sports_buffer)
            near_area = (
                float(near_geom.area)
                if near_geom is not None and not near_geom.is_empty
                else 0.0
            )
        else:
            near_area = 0.0

        near_ratio = float(near_area / green_area) if green_area > 0.0 else None

        if sports_union is not None and not sports_union.is_empty:
            nearest_sport = float(clipped.distance(sports_union))
        else:
            nearest_sport = None

        if source_id is None or (isinstance(source_id, float) and pd.isna(source_id)):
            out_source_id = row_idx
        else:
            try:
                out_source_id = int(source_id)
            except Exception:
                out_source_id = source_id

        rows.append(
            {
                "source_id": out_source_id,
                "green_area_m2": green_area,
                "near_sport_area_m2": near_area,
                "near_ratio": near_ratio,
                "nearest_sport_m": nearest_sport,
            }
        )
        geometries.append(clipped)

    columns = [
        "source_id",
        "green_area_m2",
        "near_sport_area_m2",
        "near_ratio",
        "nearest_sport_m",
        "geometry",
    ]

    if rows:
        result = gpd.GeoDataFrame(rows, geometry=geometries, crs=TARGET_CRS)
        result = result[columns]
    else:
        result = gpd.GeoDataFrame(
            {col: [] for col in columns[:-1]},
            geometry=[],
            crs=TARGET_CRS,
        )
        result = result[columns]

    os.makedirs("outputs", exist_ok=True)
    output_path = "outputs/result.gpkg"

    if os.path.exists(output_path):
        os.remove(output_path)

    result.to_file(output_path, driver="GPKG", layer="result", index=False)


if __name__ == "__main__":
    main()