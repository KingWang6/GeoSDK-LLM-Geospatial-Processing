import os
import geopandas as gpd
import shapely.ops as ops
from shapely.geometry import LineString, MultiLineString, GeometryCollection

INPUT_PATHS = {
    "bus_routes": "inputs/resource_003.gpkg",
    "reach15": "inputs/resource_000.gpkg",
    "reach30": "inputs/resource_001.gpkg",
    "reach45": "inputs/resource_002.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_CRS = "EPSG:32650"


def extract_line_parts(geom):
    """Return a list of LineString parts from a possibly mixed geometry."""
    parts = []
    if geom is None or geom.is_empty:
        return parts
    if isinstance(geom, LineString):
        parts.append(geom)
    elif isinstance(geom, MultiLineString):
        parts.extend(list(geom.geoms))
    elif isinstance(geom, GeometryCollection):
        for g in geom.geoms:
            parts.extend(extract_line_parts(g))
    return parts


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load inputs and reproject to the metric working CRS
    bus = gpd.read_file(INPUT_PATHS["bus_routes"], engine="pyogrio").to_crs(OUTPUT_CRS)
    r15 = gpd.read_file(INPUT_PATHS["reach15"], engine="pyogrio").to_crs(OUTPUT_CRS)
    r30 = gpd.read_file(INPUT_PATHS["reach30"], engine="pyogrio").to_crs(OUTPUT_CRS)
    r45 = gpd.read_file(INPUT_PATHS["reach45"], engine="pyogrio").to_crs(OUTPUT_CRS)

    # Dissolve each reach into a single polygonal geometry
    a15 = ops.unary_union(r15.geometry).buffer(0)
    a30 = ops.unary_union(r30.geometry).buffer(0)
    a45 = ops.unary_union(r45.geometry).buffer(0)

    # Define mutually exclusive zones
    zone_15 = a15
    zone_30 = a30.difference(a15).buffer(0)
    zone_45 = a45.difference(ops.unary_union([a15, a30])).buffer(0)

    zones = {
        15: zone_15,
        30: zone_30,
        45: zone_45,
    }

    # Accumulate clipped line parts per (band_id, source_id)
    combo_lines = {}
    for band_id, zone_geom in zones.items():
        if zone_geom is None or zone_geom.is_empty:
            continue
        for _, row in bus.iterrows():
            src_geom = row.geometry
            if src_geom is None or src_geom.is_empty:
                continue
            inter = src_geom.intersection(zone_geom)
            parts = extract_line_parts(inter)
            if not parts:
                continue
            key = (band_id, int(row["source_id"]))
            combo_lines.setdefault(key, []).extend(parts)

    # Build output rows, keeping only combinations with positive length
    rows = []
    for (band_id, source_id), parts in combo_lines.items():
        geom = ops.unary_union(parts)
        length = float(geom.length)
        if length > 0.0:
            rows.append(
                {
                    "band_id": band_id,
                    "source_id": source_id,
                    "inside_length_m": length,
                    "geometry": geom,
                }
            )

    out_gdf = gpd.GeoDataFrame(rows, crs=OUTPUT_CRS)
    out_gdf = out_gdf[["band_id", "source_id", "inside_length_m", "geometry"]]

    # Sort for deterministic output
    out_gdf = out_gdf.sort_values(by=["band_id", "source_id"]).reset_index(drop=True)

    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()