import os
import numpy as np
import pandas as pd
import geopandas as gpd

INPUT_METRO = "inputs/resource_000.gpkg"
INPUT_AOI = "inputs/resource_001.gpkg"
INPUT_BUS = "inputs/resource_002.gpkg"
OUTPUT = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def union_geometry(gdf):
    if hasattr(gdf.geometry, "union_all"):
        return gdf.geometry.union_all()
    return gdf.unary_union


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    metro = gpd.read_file(INPUT_METRO, engine="pyogrio")
    aoi = gpd.read_file(INPUT_AOI, engine="pyogrio")
    bus = gpd.read_file(INPUT_BUS, engine="pyogrio")

    metro = metro.to_crs(TARGET_CRS)
    aoi = aoi.to_crs(TARGET_CRS)
    bus = bus.to_crs(TARGET_CRS)

    aoi_union = union_geometry(aoi)

    metro_in = metro[metro.geometry.covered_by(aoi_union)].copy()
    metro_in["source_id"] = metro_in["source_id"].astype(int)
    metro_in = metro_in.sort_values("source_id").reset_index(drop=True)

    bus_in_aoi = bus[bus.geometry.covered_by(aoi_union)].copy()
    bus_xy = bus_in_aoi["xy_id"].reset_index(drop=True)

    if len(bus_in_aoi) > 0:
        bus_coords = np.column_stack(
            (bus_in_aoi.geometry.x.values, bus_in_aoi.geometry.y.values)
        )
    else:
        bus_coords = np.empty((0, 2))

    rows = []
    geoms = []

    for _, st in metro_in.iterrows():
        sid = int(st["source_id"])
        center = st.geometry
        cx, cy = center.x, center.y

        if len(bus_coords) > 0:
            dists = np.hypot(bus_coords[:, 0] - cx, bus_coords[:, 1] - cy)
            inner_mask = dists <= 300.0
            cum600_mask = dists <= 600.0
            outer_mask = (~inner_mask) & cum600_mask

            inner_records = int(inner_mask.sum())
            outer_records = int(outer_mask.sum())
            inner_unique = int(bus_xy[inner_mask].dropna().nunique())
            outer_unique = int(bus_xy[outer_mask].dropna().nunique())
        else:
            inner_records = 0
            outer_records = 0
            inner_unique = 0
            outer_unique = 0

        buf300 = center.buffer(300.0)
        buf600 = center.buffer(600.0)

        inner_geom = buf300
        outer_geom = buf600.difference(buf300)

        rows.append(
            {
                "source_id": sid,
                "ring_id": 1,
                "inner_m": 0.0,
                "outer_m": 300.0,
                "record_count": inner_records,
                "unique_xy_count": inner_unique,
            }
        )
        geoms.append(inner_geom)

        rows.append(
            {
                "source_id": sid,
                "ring_id": 2,
                "inner_m": 300.0,
                "outer_m": 600.0,
                "record_count": outer_records,
                "unique_xy_count": outer_unique,
            }
        )
        geoms.append(outer_geom)

    out = gpd.GeoDataFrame(rows, geometry=geoms, crs=TARGET_CRS)
    out = out[
        [
            "source_id",
            "ring_id",
            "inner_m",
            "outer_m",
            "record_count",
            "unique_xy_count",
            "geometry",
        ]
    ]

    out.to_file(OUTPUT, driver="GPKG", layer="result", engine="pyogrio")
    print(f"Wrote {len(out)} rows to {OUTPUT}")


if __name__ == "__main__":
    main()