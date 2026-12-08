import os
import geopandas as gpd

INPUT_PATHS = {
    "bus_stops": "inputs/resource_000.gpkg",
    "reach15": "inputs/resource_001.gpkg",
    "reach30": "inputs/resource_002.gpkg",
    "reach45": "inputs/resource_003.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_CRS = "EPSG:32650"

LABEL_ORDER = [
    (15, INPUT_PATHS["reach15"]),
    (30, INPUT_PATHS["reach30"]),
    (45, INPUT_PATHS["reach45"]),
]


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    bus = gpd.read_file(INPUT_PATHS["bus_stops"]).to_crs(OUTPUT_CRS)

    rows = []
    covered_xy = set()

    for minutes, reach_path in LABEL_ORDER:
        reach = gpd.read_file(reach_path).to_crs(OUTPUT_CRS)
        fused = reach.geometry.unary_union

        matched = bus.loc[bus.geometry.intersects(fused)]

        bus_records = int(len(matched))
        xy_set = set(matched["xy_id"].dropna().unique())
        bus_unique_xy = int(len(xy_set))

        new_xy = xy_set - covered_xy
        new_unique_xy = int(len(new_xy))

        covered_xy |= xy_set

        rows.append(
            {
                "minutes": int(minutes),
                "bus_records": bus_records,
                "bus_unique_xy": bus_unique_xy,
                "new_unique_xy": new_unique_xy,
                "geometry": fused,
            }
        )

    result = gpd.GeoDataFrame(rows, crs=OUTPUT_CRS)
    result = result[
        ["minutes", "bus_records", "bus_unique_xy", "new_unique_xy", "geometry"]
    ]

    result.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()