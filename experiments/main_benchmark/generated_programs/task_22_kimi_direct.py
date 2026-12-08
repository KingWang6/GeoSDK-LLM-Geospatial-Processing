import os
import geopandas as gpd
import shapely
from shapely.geometry import MultiLineString
from shapely.ops import unary_union

INPUTS = {
    "campus_roads": "inputs/resource_000.gpkg",
    "campus": "inputs/resource_001.gpkg",
    "sports": "inputs/resource_002.gpkg",
}
OUTPUT = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def keep_lineal(geom):
    """Return only the lineal parts of a geometry as a LineString/MultiLineString."""
    if geom is None or geom.is_empty:
        return MultiLineString()
    if geom.geom_type in ("LineString", "MultiLineString"):
        return geom
    if geom.geom_type == "GeometryCollection":
        parts = [
            g for g in geom.geoms
            if g.geom_type in ("LineString", "MultiLineString")
        ]
        if not parts:
            return MultiLineString()
        return unary_union(parts)
    return MultiLineString()


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    roads = gpd.read_file(INPUTS["campus_roads"])
    campus = gpd.read_file(INPUTS["campus"])
    sports = gpd.read_file(INPUTS["sports"])

    # Reproject to the metric CRS for distance/area calculations.
    roads_utm = roads.to_crs(TARGET_CRS)
    campus_utm = campus.to_crs(TARGET_CRS)
    sports_utm = sports.to_crs(TARGET_CRS)

    campus_union = campus_utm.unary_union
    sports_buffer = sports_utm.unary_union.buffer(100.0)

    # Clip roads to the campus area.
    campus_mask = gpd.GeoDataFrame(geometry=[campus_union], crs=TARGET_CRS)
    clipped = gpd.clip(roads_utm, campus_mask)

    rows = []
    for _, row in clipped.iterrows():
        geom = keep_lineal(row.geometry)
        if geom.is_empty:
            continue

        inside_length = geom.length
        if inside_length <= 0:
            continue

        near_geom = geom.intersection(sports_buffer)
        near_length = near_geom.length if not near_geom.is_empty else 0.0
        near_ratio = near_length / inside_length

        rows.append({
            "source_id": row["source_id"],
            "inside_length_m": float(inside_length),
            "near_sport_length_m": float(near_length),
            "near_ratio": float(near_ratio),
            "geometry": geom,
        })

    out = gpd.GeoDataFrame(
        rows,
        columns=[
            "source_id",
            "inside_length_m",
            "near_sport_length_m",
            "near_ratio",
            "geometry",
        ],
        crs=TARGET_CRS,
    )
    out = out.sort_values("source_id").reset_index(drop=True)
    out.to_file(OUTPUT, driver="GPKG", layer="result", index=False)


if __name__ == "__main__":
    main()