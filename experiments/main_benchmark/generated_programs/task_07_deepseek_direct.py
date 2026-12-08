import os
import geopandas as gpd
from shapely.ops import unary_union
from shapely.geometry import Polygon, MultiPolygon
from shapely.validation import make_valid

# Inputs are registered resources; paths are relative to the working directory.
INPUTS = [
    ("reach15", "inputs/resource_000.gpkg", 15),
    ("reach30", "inputs/resource_001.gpkg", 30),
    ("reach45", "inputs/resource_002.gpkg", 45),
]

TARGET_CRS = "EPSG:32650"
OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_LAYER = "result"


def empty_polygon():
    return Polygon()


def safe_make_valid(geom):
    try:
        if geom is not None and not geom.is_empty and not geom.is_valid:
            return make_valid(geom)
    except Exception:
        pass
    return geom


def read_dissolved_union(path):
    """Read a polygon vector layer, reproject to the target CRS, and dissolve all geometry."""
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        # The supplied resources are known to be EPSG:4326, but do not silently
        # reinterpret if a CRS is already present.
        gdf = gdf.set_crs("EPSG:4326")
    gdf = gdf.to_crs(TARGET_CRS)

    geoms = []
    for geom in gdf.geometry.values:
        if geom is None:
            continue
        if geom.is_empty:
            continue
        geom = safe_make_valid(geom)
        geoms.append(geom)

    if not geoms:
        return empty_polygon()

    try:
        dissolved = unary_union(geoms)
    except Exception:
        # Fallback: repair geometries that caused the union failure.
        repaired = []
        for geom in geoms:
            try:
                repaired.append(make_valid(geom))
            except Exception:
                pass
        dissolved = unary_union(repaired) if repaired else empty_polygon()

    if dissolved is None:
        return empty_polygon()
    return dissolved


def union_all(geom_list):
    """Union a list of geometries, ignoring empty/None entries."""
    valid = [g for g in geom_list if g is not None and not g.is_empty]
    if not valid:
        return empty_polygon()
    return unary_union(valid)


def difference_area(geom_a, geom_b):
    """Area of geom_a minus geom_b, using planar coordinates of the current CRS."""
    if geom_a is None or geom_a.is_empty:
        return 0.0
    if geom_b is None or geom_b.is_empty:
        diff = geom_a
    else:
        diff = geom_a.difference(geom_b)
    return float(diff.area)


def as_multipolygon(geom):
    """Normalize output geometry to MultiPolygon for a stable single GeoPackage layer."""
    if geom is None or geom.is_empty:
        return MultiPolygon()
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    if isinstance(geom, MultiPolygon):
        return geom

    # Handle GeometryCollection-like results by extracting polygon components.
    polygons = []
    if hasattr(geom, "geoms"):
        for part in geom.geoms:
            if isinstance(part, Polygon):
                polygons.append(part)
            elif isinstance(part, MultiPolygon):
                polygons.extend(list(part.geoms))
    return MultiPolygon(polygons)


# Dissolve each label set independently in the target projected CRS.
labels = []
unions = []
for _name, path, minutes in INPUTS:
    labels.append(int(minutes))
    unions.append(read_dissolved_union(path))

rows = []
for index, minutes in enumerate(labels):
    current_union = unions[index]

    total_area = float(current_union.area) if current_union is not None else 0.0

    if index == 0:
        # First label: new area equals its own area; no previous label.
        new_area = total_area
        lost_area = 0.0
    else:
        # New area relative to the union of all earlier label sets.
        earlier_union = union_all(unions[:index])
        new_area = difference_area(current_union, earlier_union)

        # Area in the immediately previous label's dissolved set that is no
        # longer covered by this label's dissolved set.
        previous_union = unions[index - 1]
        lost_area = difference_area(previous_union, current_union)

    rows.append(
        {
            "minutes": minutes,
            "area_m2": total_area,
            "new_vs_earlier_m2": float(new_area),
            "lost_vs_previous_m2": float(lost_area),
            "geometry": as_multipolygon(current_union),
        }
    )

output_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=TARGET_CRS)
output_gdf = output_gdf[
    [
        "minutes",
        "area_m2",
        "new_vs_earlier_m2",
        "lost_vs_previous_m2",
        "geometry",
    ]
]

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
if os.path.exists(OUTPUT_PATH):
    os.remove(OUTPUT_PATH)

output_gdf.to_file(OUTPUT_PATH, layer=OUTPUT_LAYER, driver="GPKG")