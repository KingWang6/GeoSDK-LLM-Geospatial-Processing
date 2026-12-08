import os
import geopandas as gpd
import shapely
from shapely import make_valid, unary_union, get_parts

TARGET_CRS = "EPSG:32650"
OUT_PATH = "outputs/result.gpkg"

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)


def union_valid(geometries):
    """Union geometries after making them valid."""
    parts = [make_valid(g) for g in geometries if g is not None]
    if not parts:
        return shapely.GeometryCollection()
    return unary_union(parts)


def normalize_polygonal(geom):
    """Return a Polygon/MultiPolygon, or an empty MultiPolygon."""
    if geom is None or geom.is_empty:
        return shapely.MultiPolygon()
    geom = make_valid(geom)
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    polys = [
        p for p in get_parts(geom)
        if p.geom_type in ("Polygon", "MultiPolygon")
    ]
    if not polys:
        return shapely.MultiPolygon()
    return unary_union(polys)


# Load inputs
district = gpd.read_file("inputs/resource_000.gpkg").to_crs(TARGET_CRS)
metro = gpd.read_file("inputs/resource_001.gpkg").to_crs(TARGET_CRS)
bus = gpd.read_file("inputs/resource_002.gpkg").to_crs(TARGET_CRS)

# District union and total area
district_union = union_valid(district.geometry.tolist())
district_area = district_union.area
if district_area == 0:
    raise ValueError("District has zero area after reprojection.")

# Build class buffers (dissolve overlaps within each class)
bus_buffer = union_valid(bus.geometry.buffer(300).tolist())
metro_buffer = union_valid(metro.geometry.buffer(800).tolist())

# Restrict proximity ranges to the district boundary
bus_zone = district_union.intersection(bus_buffer)
metro_zone = district_union.intersection(metro_buffer)

# Four mutually exclusive regions
bus_only = bus_zone.difference(metro_zone)
metro_only = metro_zone.difference(bus_zone)
both = bus_zone.intersection(metro_zone)
neither = district_union.difference(unary_union([bus_zone, metro_zone]))

# Assemble output
records = []
for category, geom in [
    ("bus_only", bus_only),
    ("metro_only", metro_only),
    ("both", both),
    ("neither", neither),
]:
    geom = normalize_polygonal(geom)
    area = float(geom.area)
    ratio = area / district_area
    records.append({
        "category": category,
        "geometry": geom,
        "area_m2": area,
        "district_ratio": ratio,
    })

out_gdf = gpd.GeoDataFrame(
    records,
    columns=["category", "geometry", "area_m2", "district_ratio"],
    crs=TARGET_CRS,
)

out_gdf.to_file(OUT_PATH, driver="GPKG", layer="result", index=False)
print(f"Wrote {OUT_PATH}")