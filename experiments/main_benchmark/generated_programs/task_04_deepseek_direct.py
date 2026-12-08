import os

import geopandas as gpd
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.ops import unary_union


INPUT_DISTRICT = "inputs/resource_000.gpkg"
INPUT_METRO = "inputs/resource_001.gpkg"
INPUT_BUS = "inputs/resource_002.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
BUS_BUFFER_M = 300.0
METRO_BUFFER_M = 800.0


def normalize_to_multipolygon(geom):
    """Extract polygonal parts only and return a MultiPolygon."""
    if geom is None or geom.is_empty:
        return MultiPolygon([])

    polygons = []

    def collect_polygons(g):
        if g is None or g.is_empty:
            return
        if isinstance(g, Polygon):
            polygons.append(g)
        elif isinstance(g, MultiPolygon):
            polygons.extend(list(g.geoms))
        elif isinstance(g, GeometryCollection):
            for part in g.geoms:
                collect_polygons(part)

    collect_polygons(geom)

    if not polygons:
        return MultiPolygon([])

    merged = unary_union(polygons)
    if merged is None or merged.is_empty:
        return MultiPolygon([])

    if isinstance(merged, Polygon):
        return MultiPolygon([merged])

    if isinstance(merged, MultiPolygon):
        return merged

    polygons_again = []

    def collect_again(g):
        if g is None or g.is_empty:
            return
        if isinstance(g, Polygon):
            polygons_again.append(g)
        elif isinstance(g, MultiPolygon):
            polygons_again.extend(list(g.geoms))
        elif isinstance(g, GeometryCollection):
            for part in g.geoms:
                collect_again(part)

    collect_again(merged)

    if not polygons_again:
        return MultiPolygon([])

    merged_again = unary_union(polygons_again)
    if isinstance(merged_again, Polygon):
        return MultiPolygon([merged_again])
    if isinstance(merged_again, MultiPolygon):
        return merged_again
    return MultiPolygon([])


def main():
    district = gpd.read_file(INPUT_DISTRICT)
    metro = gpd.read_file(INPUT_METRO)
    bus = gpd.read_file(INPUT_BUS)

    district = district.copy()
    metro = metro.copy()
    bus = bus.copy()

    # source_id is the original zero-based row number.
    district["source_id"] = range(len(district))
    metro["source_id"] = range(len(metro))
    bus["source_id"] = range(len(bus))

    # bus xy_id is assigned from exact coordinate pairs before reprojection.
    coord_to_xy_id = {}
    xy_ids = []
    for geom in bus.geometry:
        if geom is None or geom.is_empty:
            key = None
        else:
            key = (geom.x, geom.y)
        if key not in coord_to_xy_id:
            coord_to_xy_id[key] = len(coord_to_xy_id)
        xy_ids.append(coord_to_xy_id[key])
    bus["xy_id"] = xy_ids

    district = district.to_crs(TARGET_CRS)
    metro = metro.to_crs(TARGET_CRS)
    bus = bus.to_crs(TARGET_CRS)

    district_union = unary_union(district.geometry.tolist())
    if district_union is None or district_union.is_empty:
        district_area = 0.0
    else:
        district_area = float(district_union.area)

    bus_buffer_geoms = [
        geom.buffer(BUS_BUFFER_M)
        for geom in bus.geometry
        if geom is not None and not geom.is_empty
    ]
    if bus_buffer_geoms:
        bus_union = unary_union(bus_buffer_geoms)
    else:
        bus_union = GeometryCollection()

    metro_buffer_geoms = [
        geom.buffer(METRO_BUFFER_M)
        for geom in metro.geometry
        if geom is not None and not geom.is_empty
    ]
    if metro_buffer_geoms:
        metro_union = unary_union(metro_buffer_geoms)
    else:
        metro_union = GeometryCollection()

    if district_union is None or district_union.is_empty:
        bus_clip = GeometryCollection()
        metro_clip = GeometryCollection()
    else:
        bus_clip = (
            bus_union.intersection(district_union)
            if not bus_union.is_empty
            else GeometryCollection()
        )
        metro_clip = (
            metro_union.intersection(district_union)
            if not metro_union.is_empty
            else GeometryCollection()
        )

    if bus_clip.is_empty:
        bus_only_geom = GeometryCollection()
    else:
        bus_only_geom = bus_clip.difference(metro_clip)

    if metro_clip.is_empty:
        metro_only_geom = GeometryCollection()
    else:
        metro_only_geom = metro_clip.difference(bus_clip)

    if bus_clip.is_empty or metro_clip.is_empty:
        both_geom = GeometryCollection()
    else:
        both_geom = bus_clip.intersection(metro_clip)

    if district_union is None or district_union.is_empty:
        neither_geom = GeometryCollection()
    else:
        covered = unary_union([bus_clip, metro_clip])
        if covered is None or covered.is_empty:
            neither_geom = district_union
        else:
            neither_geom = district_union.difference(covered)

    category_geometries = [
        ("bus_only", normalize_to_multipolygon(bus_only_geom)),
        ("metro_only", normalize_to_multipolygon(metro_only_geom)),
        ("both", normalize_to_multipolygon(both_geom)),
        ("neither", normalize_to_multipolygon(neither_geom)),
    ]

    rows = []
    for category, geom in category_geometries:
        area_m2 = float(geom.area) if geom is not None and not geom.is_empty else 0.0
        district_ratio = (
            float(area_m2 / district_area) if district_area > 0.0 else 0.0
        )
        rows.append(
            {
                "category": category,
                "area_m2": area_m2,
                "district_ratio": district_ratio,
                "geometry": geom,
            }
        )

    result = gpd.GeoDataFrame(
        rows,
        geometry="geometry",
        crs=TARGET_CRS,
    )
    result = result[["category", "area_m2", "district_ratio", "geometry"]]

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    result.to_file(
        OUTPUT_PATH,
        layer="result",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()