import os
import geopandas as gpd
import pandas as pd
import numpy as np
from shapely import STRtree
from shapely.geometry import MultiLineString
from shapely.ops import unary_union

TARGET_CRS = "EPSG:32650"
BUFFER_DIST = 400.0

INPUT_DISTRICT = "inputs/resource_000.gpkg"
INPUT_BUS = "inputs/resource_001.gpkg"
INPUT_METRO = "inputs/resource_002.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"

def extract_lines(geom):
    if geom is None or geom.is_empty:
        return MultiLineString()
    if geom.geom_type in ("LineString", "MultiLineString"):
        return geom
    if geom.geom_type == "GeometryCollection":
        parts = [g for g in geom.geoms if g.geom_type in ("LineString", "MultiLineString")]
        if not parts:
            return MultiLineString()
        return unary_union(parts)
    return MultiLineString()

def main():
    os.makedirs("outputs", exist_ok=True)

    district = gpd.read_file(INPUT_DISTRICT).to_crs(TARGET_CRS)
    bus = gpd.read_file(INPUT_BUS).to_crs(TARGET_CRS)
    metro = gpd.read_file(INPUT_METRO).to_crs(TARGET_CRS)

    bus["source_id"] = bus["source_id"].astype(int)
    metro["source_id"] = metro["source_id"].astype(int)

    bus = bus[["source_id", "geometry"]]
    metro = metro[["source_id", "geometry"]]

    clipped = gpd.clip(bus, district)
    clipped["geometry"] = clipped.geometry.apply(extract_lines)
    clipped["seg_length"] = clipped.geometry.length

    grouped = (
        clipped.groupby("source_id")
        .agg(
            geometry=("geometry", lambda gs: unary_union(gs.tolist())),
            inside_length_m=("seg_length", "sum"),
        )
        .reset_index()
    )

    all_ids = pd.DataFrame({"source_id": sorted(bus["source_id"].unique())})
    grouped = all_ids.merge(grouped, on="source_id", how="left")
    grouped["geometry"] = grouped["geometry"].apply(
        lambda g: g if g is not None and not g.is_empty else MultiLineString()
    )
    grouped["inside_length_m"] = grouped["inside_length_m"].fillna(0.0)

    metro_geoms = metro.geometry.tolist()
    metro_ids = metro["source_id"].tolist()
    tree = STRtree(metro_geoms)

    counts = []
    tol = 1e-6
    for geom in grouped["geometry"]:
        if geom is None or geom.is_empty:
            counts.append(0)
            continue
        buf = geom.buffer(BUFFER_DIST)
        candidates = tree.query(buf, predicate="intersects")
        near_ids = set()
        for idx in candidates:
            pt = metro_geoms[idx]
            if geom.distance(pt) <= BUFFER_DIST + tol:
                near_ids.add(metro_ids[idx])
        counts.append(len(near_ids))

    grouped["near_metro_count"] = counts

    out = gpd.GeoDataFrame(
        grouped[["source_id", "inside_length_m", "near_metro_count", "geometry"]],
        geometry="geometry",
        crs=TARGET_CRS,
    )
    out["source_id"] = out["source_id"].astype(int)
    out["near_metro_count"] = out["near_metro_count"].astype(int)

    out.to_file(OUTPUT_PATH, driver="GPKG", engine="pyogrio", layer="result", index=False)

if __name__ == "__main__":
    main()