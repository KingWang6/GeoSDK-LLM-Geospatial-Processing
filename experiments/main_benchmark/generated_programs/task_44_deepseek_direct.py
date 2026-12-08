import os
import numpy as np
import pandas as pd
import geopandas as gpd

STREETS_PATH = "inputs/resource_000.gpkg"
OFFICES_PATH = "inputs/resource_001.gpkg"
OUT_PATH = "outputs/result.gpkg"
CRS = "EPSG:32651"


def main():
    streets = gpd.read_file(STREETS_PATH)
    offices = gpd.read_file(OFFICES_PATH)

    if streets.crs is None:
        streets = streets.set_crs(CRS, allow_override=True)
    elif str(streets.crs).upper() != CRS:
        streets = streets.to_crs(CRS)

    if offices.crs is None:
        offices = offices.set_crs(CRS, allow_override=True)
    elif str(offices.crs).upper() != CRS:
        offices = offices.to_crs(CRS)

    streets = streets.reset_index(drop=True)
    offices = offices.reset_index(drop=True)

    # Preserve existing source_id when supplied; otherwise assign source row numbers.
    if "source_id" not in streets.columns:
        streets["source_id"] = np.arange(1, len(streets) + 1, dtype=np.int64)

    if "source_id" not in offices.columns:
        offices["source_id"] = np.arange(1, len(offices) + 1, dtype=np.int64)

    streets_length = streets.geometry.length.astype(float)

    if len(offices) == 0:
        nearest_id = pd.Series(pd.array([pd.NA] * len(streets), dtype="Int64"))
        nearest_distance = pd.Series(np.full(len(streets), np.nan, dtype=float))

        result = gpd.GeoDataFrame(
            {
                "source_id": streets["source_id"],
                "length_m": streets_length,
                "nearest_id": nearest_id,
                "nearest_distance": nearest_distance,
                "geometry": streets.geometry,
            },
            geometry="geometry",
            crs=streets.crs,
        )
    else:
        left = streets[["source_id", "geometry"]].copy()
        right = offices[["source_id", "geometry"]].rename(
            columns={"source_id": "nearest_id"}
        )

        joined = gpd.sjoin_nearest(
            left,
            right,
            how="left",
            distance_col="nearest_distance",
        )

        # On equal distances, select the office with the smaller source_id.
        joined = joined.sort_values(
            by=["source_id", "nearest_distance", "nearest_id"],
            ascending=[True, True, True],
            na_position="last",
        )

        nearest = joined.drop_duplicates(subset=["source_id"], keep="first")
        nearest = nearest[["source_id", "nearest_id", "nearest_distance"]]

        result = streets[["source_id", "geometry"]].merge(
            nearest, on="source_id", how="left"
        )

        result["length_m"] = streets.geometry.length.to_numpy()
        result = result[
            [
                "source_id",
                "length_m",
                "nearest_id",
                "nearest_distance",
                "geometry",
            ]
        ]

    # Keep nearest_id as an integer field with NULL support when possible.
    try:
        if result["nearest_id"].notna().all():
            result["nearest_id"] = result["nearest_id"].astype("int64")
        else:
            result["nearest_id"] = result["nearest_id"].astype("Int64")
    except (ValueError, TypeError):
        pass

    result = result[
        ["source_id", "length_m", "nearest_id", "nearest_distance", "geometry"]
    ]

    if result.crs != CRS:
        result = result.to_crs(CRS)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    result.to_file(OUT_PATH, layer="result", driver="GPKG")


if __name__ == "__main__":
    main()