from pathlib import Path

import geopandas as gpd
from shapely.geometry import GeometryCollection

TARGET_CRS = "EPSG:32650"

BUS_PATH = "inputs/resource_000.gpkg"
REACH_INPUTS = [
    (15, "inputs/resource_001.gpkg"),
    (30, "inputs/resource_002.gpkg"),
    (45, "inputs/resource_003.gpkg"),
]
OUT_PATH = "outputs/result.gpkg"


def read_vector(path, fallback_crs="EPSG:4326"):
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        gdf = gdf.set_crs(fallback_crs)
    return gdf


def union_geometries(gdf):
    if gdf is None or len(gdf) == 0:
        return GeometryCollection()
    try:
        geom = gdf.geometry.union_all()
    except AttributeError:
        geom = gdf.geometry.unary_union
    if geom is None:
        return GeometryCollection()
    return geom


def main():
    bus = read_vector(BUS_PATH)
    bus_proj = bus.to_crs(TARGET_CRS)

    rows = []
    geometries = []
    previous_xy = set()

    for minutes, path in sorted(REACH_INPUTS, key=lambda item: item[0]):
        reach = read_vector(path)
        reach_proj = reach.to_crs(TARGET_CRS)

        fused = union_geometries(reach_proj)

        if fused.is_empty:
            covered = bus.iloc[0:0]
        else:
            mask = bus_proj.geometry.intersects(fused)
            covered = bus.loc[mask]

        bus_records = int(len(covered))

        if "xy_id" in covered.columns:
            xy_ids = set(covered["xy_id"].dropna().tolist())
        else:
            xy_ids = set()

        new_xy_ids = xy_ids - previous_xy

        bus_unique_xy = int(len(xy_ids))
        new_unique_xy = int(len(new_xy_ids))

        rows.append(
            {
                "minutes": int(minutes),
                "bus_records": bus_records,
                "bus_unique_xy": bus_unique_xy,
                "new_unique_xy": new_unique_xy,
            }
        )

        previous_xy.update(xy_ids)
        geometries.append(fused)

    result = gpd.GeoDataFrame(rows, geometry=geometries, crs=TARGET_CRS)
    result = result[
        ["minutes", "bus_records", "bus_unique_xy", "new_unique_xy", "geometry"]
    ]

    out_path = Path(OUT_PATH)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    for candidate in (
        out_path,
        Path(str(out_path) + "-wal"),
        Path(str(out_path) + "-shm"),
    ):
        try:
            candidate.unlink()
        except FileNotFoundError:
            pass

    result.to_file(
        out_path,
        layer="reach_bus_summary",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()