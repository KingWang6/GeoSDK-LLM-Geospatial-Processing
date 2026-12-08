import os
import pandas as pd
import geopandas as gpd
import shapely
from shapely.geometry import LineString, MultiLineString
from shapely.ops import unary_union

BUS_PATH = "inputs/resource_002.gpkg"
DISTRICT_PATH = "inputs/resource_000.gpkg"
METRO_PATH = "inputs/resource_001.gpkg"
OUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
NEAR_DIST = 100.0


def extract_line_parts(geom):
    if geom is None or geom.is_empty:
        return []
    gt = geom.geom_type
    if gt == "LineString":
        return [geom]
    if gt in ("MultiLineString", "GeometryCollection"):
        parts = []
        for part in geom.geoms:
            parts.extend(extract_line_parts(part))
        return parts
    if gt == "LinearRing":
        return [LineString(geom.coords)]
    return []


def extract_polygon_parts(geom):
    if geom is None or geom.is_empty:
        return []
    gt = geom.geom_type
    if gt == "Polygon":
        return [geom]
    if gt in ("MultiPolygon", "GeometryCollection"):
        parts = []
        for part in geom.geoms:
            parts.extend(extract_polygon_parts(part))
        return parts
    return []


def valid_geometry(geom, polygon_mode=False):
    if geom is None or geom.is_empty:
        return geom
    if geom.is_valid:
        return geom
    try:
        return shapely.make_valid(geom)
    except Exception:
        if polygon_mode:
            try:
                return geom.buffer(0)
            except Exception:
                return geom
        return geom


def main():
    district = gpd.read_file(DISTRICT_PATH)
    metro = gpd.read_file(METRO_PATH)
    bus = gpd.read_file(BUS_PATH)

    if district.crs is None:
        district = district.set_crs("EPSG:4326")
    if metro.crs is None:
        metro = metro.set_crs("EPSG:4326")
    if bus.crs is None:
        bus = bus.set_crs("EPSG:4326")

    district = district.to_crs(TARGET_CRS)
    metro = metro.to_crs(TARGET_CRS)
    bus = bus.to_crs(TARGET_CRS)

    district_parts = []
    for geom in district.geometry:
        geom = valid_geometry(geom, polygon_mode=True)
        district_parts.extend(extract_polygon_parts(geom))

    if district_parts:
        district_union = unary_union(district_parts)
        district_union = valid_geometry(district_union, polygon_mode=True)
        district_poly_parts = extract_polygon_parts(district_union)
        if district_poly_parts:
            district_union = unary_union(district_poly_parts)
    else:
        district_union = None

    metro_groups = {}
    for idx, row in metro.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        station_id = row.get("source_id", idx)
        if pd.isna(station_id):
            station_id = idx
        if geom.geom_type == "Point":
            pts = [geom]
        elif geom.geom_type == "MultiPoint":
            pts = list(geom.geoms)
        else:
            pts = [geom]
        metro_groups.setdefault(station_id, []).extend(pts)

    if "source_id" not in bus.columns:
        bus = bus.copy()
        bus["source_id"] = range(len(bus))
    bus = bus[bus.geometry.notna() & ~bus.geometry.is_empty].copy()

    rows = []
    out_geoms = []

    if district_union is not None:
        for source_id, group in bus.groupby("source_id", sort=False, dropna=False):
            seg_parts = []
            for geom in group.geometry:
                if geom is None or geom.is_empty:
                    continue
                geom = valid_geometry(geom, polygon_mode=False)
                try:
                    clipped = geom.intersection(district_union)
                except Exception:
                    continue
                seg_parts.extend(extract_line_parts(clipped))

            if not seg_parts:
                continue

            route_geom = MultiLineString(seg_parts)
            length_m = float(route_geom.length)
            if length_m <= 0.0:
                continue

            near_count = 0
            for station_pts in metro_groups.values():
                is_near = False
                for pt in station_pts:
                    if pt is None or pt.is_empty:
                        continue
                    try:
                        if route_geom.distance(pt) <= NEAR_DIST:
                            is_near = True
                            break
                    except Exception:
                        continue
                if is_near:
                    near_count += 1

            rows.append((source_id, length_m, near_count))
            out_geoms.append(route_geom)

    if rows:
        df = pd.DataFrame(rows, columns=["source_id", "inside_length_m", "near_metro_count"])
        gdf = gpd.GeoDataFrame(df, geometry=out_geoms, crs=TARGET_CRS)
        gdf["inside_length_m"] = pd.to_numeric(gdf["inside_length_m"], errors="coerce").astype("float64")
        gdf["near_metro_count"] = pd.to_numeric(gdf["near_metro_count"], errors="coerce").fillna(0).astype("int64")
        if pd.api.types.is_numeric_dtype(gdf["source_id"]):
            gdf["source_id"] = pd.to_numeric(gdf["source_id"], errors="coerce")
    else:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "inside_length_m": pd.Series(dtype="float64"),
                "near_metro_count": pd.Series(dtype="int64"),
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
        )

    gdf = gdf[["source_id", "inside_length_m", "near_metro_count", "geometry"]]

    out_dir = os.path.dirname(OUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)
    gdf.to_file(OUT_PATH, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()