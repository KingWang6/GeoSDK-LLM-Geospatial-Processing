import os
import pandas as pd
import geopandas as gpd
from shapely import make_valid, get_parts
from shapely.geometry import MultiLineString
from shapely.ops import unary_union

INPUTS = {
    "district": "inputs/resource_000.gpkg",
    "metro": "inputs/resource_001.gpkg",
    "bus_routes": "inputs/resource_002.gpkg",
}
OUTPUT = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
BUFFER_M = 100.0


def load_vector(path):
    gdf = gpd.read_file(path, engine="pyogrio")
    # source_id is the original zero-based row index
    gdf["source_id"] = range(len(gdf))
    if not gdf.is_valid.all():
        gdf["geometry"] = gdf["geometry"].apply(make_valid)
    return gdf


def line_parts(geom):
    """Return only LineString parts of a geometry, dropping points/empties."""
    if geom is None or geom.is_empty:
        return []
    parts = []
    for g in get_parts(geom):
        if g.geom_type == "LineString":
            parts.append(g)
    return parts


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    district = load_vector(INPUTS["district"])
    metro = load_vector(INPUTS["metro"])
    bus = load_vector(INPUTS["bus_routes"])

    # Work in a metric CRS for lengths and distances
    district_m = district.to_crs(TARGET_CRS)
    metro_m = metro.to_crs(TARGET_CRS)
    bus_m = bus.to_crs(TARGET_CRS)

    district_geom = unary_union(district_m.geometry)

    # Clip bus routes to the district area
    clipped = gpd.clip(bus_m, district_geom, keep_geom_type=False)

    records = []
    for _, row in clipped.iterrows():
        sid = row["source_id"]
        parts = line_parts(row.geometry)
        length = sum(part.length for part in parts)
        if length > 0.0:
            records.append(
                {
                    "source_id": sid,
                    "inside_length_m": length,
                    "geometry": unary_union(parts),
                }
            )

    if not records:
        result = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "inside_length_m": pd.Series(dtype="float64"),
                "near_metro_count": pd.Series(dtype="int64"),
                "geometry": gpd.GeoSeries(crs=TARGET_CRS),
            },
            geometry="geometry",
            crs=TARGET_CRS,
        )
        result.to_file(OUTPUT, driver="GPKG", index=False)
        return

    clipped_lines = gpd.GeoDataFrame(records, crs=TARGET_CRS)

    # Aggregate per original source_id
    agg = (
        clipped_lines.groupby("source_id")
        .agg(
            inside_length_m=("inside_length_m", "sum"),
            geometry=("geometry", lambda x: unary_union(x)),
        )
        .reset_index()
    )
    agg = gpd.GeoDataFrame(agg, crs=TARGET_CRS)

    # Count distinct metro stations within 100 m of each source_id's inside geometry
    near_counts = []
    for _, row in agg.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            near_counts.append(0)
        else:
            dists = metro_m.geometry.distance(geom)
            near = metro_m.loc[dists <= BUFFER_M, "source_id"]
            near_counts.append(int(near.nunique()))

    agg["near_metro_count"] = near_counts

    result = agg[["source_id", "inside_length_m", "near_metro_count", "geometry"]].copy()
    result = result.reset_index(drop=True)
    result["source_id"] = result["source_id"].astype("int64")
    result["near_metro_count"] = result["near_metro_count"].astype("int64")

    result.to_file(OUTPUT, driver="GPKG", index=False)


if __name__ == "__main__":
    main()