import os

import geopandas as gpd
import pandas as pd


DISTRICT_PATH = "inputs/resource_000.gpkg"
METRO_PATH = "inputs/resource_001.gpkg"
BUS_PATH = "inputs/resource_002.gpkg"
OUTPUT_PATH = "outputs/result.gpkg"


def main():
    districts = gpd.read_file(DISTRICT_PATH)
    metro = gpd.read_file(METRO_PATH)
    bus = gpd.read_file(BUS_PATH)

    districts = districts.reset_index(drop=True)
    metro = metro.reset_index(drop=True)
    bus = bus.reset_index(drop=True)

    if "source_id" not in districts.columns:
        districts["source_id"] = range(len(districts))

    if districts.crs is None:
        districts = districts.set_crs("EPSG:4326")
    source_crs = districts.crs

    # Bus coordinate-position key must be based on pre-reprojection coordinates.
    bus = bus.copy()
    bus["_xy_key"] = list(zip(bus.geometry.x, bus.geometry.y))

    if metro.crs is None:
        metro = metro.set_crs(source_crs)
    elif metro.crs != source_crs:
        metro = metro.to_crs(source_crs)

    if bus.crs is None:
        bus = bus.set_crs(source_crs)
    elif bus.crs != source_crs:
        bus = bus.to_crs(source_crs)

    districts["_district_row"] = range(len(districts))
    zones = districts[["_district_row", "geometry"]]

    if len(metro) > 0:
        metro_join = gpd.sjoin(
            metro[["geometry"]],
            zones,
            how="inner",
            predicate="intersects",
        )
        metro_counts = metro_join.groupby("_district_row").size()
    else:
        metro_counts = pd.Series(dtype="int64")

    metro_counts = metro_counts.reindex(
        range(len(districts)), fill_value=0
    ).astype("int64")

    if len(bus) > 0:
        bus_join = gpd.sjoin(
            bus[["_xy_key", "geometry"]],
            zones,
            how="inner",
            predicate="intersects",
        )
        bus_counts = bus_join.groupby("_district_row").size()
        bus_unique_xy = bus_join.groupby("_district_row")["_xy_key"].nunique()
    else:
        bus_counts = pd.Series(dtype="int64")
        bus_unique_xy = pd.Series(dtype="int64")

    bus_counts = bus_counts.reindex(
        range(len(districts)), fill_value=0
    ).astype("int64")
    bus_unique_xy = bus_unique_xy.reindex(
        range(len(districts)), fill_value=0
    ).astype("int64")

    result = gpd.GeoDataFrame(
        {
            "source_id": districts["source_id"].values,
            "metro_records": metro_counts.values,
            "bus_records": bus_counts.values,
            "bus_unique_xy": bus_unique_xy.values,
            "geometry": districts.geometry.values,
        },
        geometry="geometry",
        crs=source_crs,
    )

    result = result.to_crs("EPSG:32650")
    result = result[
        [
            "source_id",
            "metro_records",
            "bus_records",
            "bus_unique_xy",
            "geometry",
        ]
    ]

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