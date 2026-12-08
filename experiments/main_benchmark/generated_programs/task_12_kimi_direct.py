import os
import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union

INPUT_PATHS = {
    "campus": "inputs/resource_000.gpkg",
    "green": "inputs/resource_001.gpkg",
    "water": "inputs/resource_002.gpkg",
    "sports": "inputs/resource_003.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
OUTPUT_CRS = "EPSG:32650"
BUFFER_DIST = 50.0


def ensure_source_id(gdf):
    """Keep only source_id and geometry; source_id is the original zero-based row index."""
    if "source_id" not in gdf.columns:
        gdf = gdf.copy()
        gdf["source_id"] = range(len(gdf))
    gdf["source_id"] = pd.to_numeric(gdf["source_id"], errors="coerce").astype(int)
    return gdf[["source_id", "geometry"]].copy()


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load inputs and reproject to the metric output CRS.
    campus = gpd.read_file(INPUT_PATHS["campus"], engine="pyogrio").to_crs(OUTPUT_CRS)
    green = ensure_source_id(
        gpd.read_file(INPUT_PATHS["green"], engine="pyogrio")
    ).to_crs(OUTPUT_CRS)
    water = ensure_source_id(
        gpd.read_file(INPUT_PATHS["water"], engine="pyogrio")
    ).to_crs(OUTPUT_CRS)
    sports = ensure_source_id(
        gpd.read_file(INPUT_PATHS["sports"], engine="pyogrio")
    ).to_crs(OUTPUT_CRS)

    # Restrict green and water to the campus area ("校内").
    campus_union = unary_union(campus.geometry)
    green["geometry"] = green.geometry.intersection(campus_union)
    green = green[~green.geometry.is_empty].reset_index(drop=True)
    green_union = unary_union(green.geometry)

    water["geometry"] = water.geometry.intersection(campus_union)
    water = water[~water.geometry.is_empty].reset_index(drop=True)

    results = []
    for _, row in sports.iterrows():
        facility = row.geometry
        sid = int(row["source_id"])

        # De-duplicated green area within a 50 m buffer.
        buffered = facility.buffer(BUFFER_DIST)
        green_within = buffered.intersection(green_union)
        green_area = float(green_within.area)

        # Shortest planar distance to the nearest campus water body.
        if len(water) == 0:
            nearest_id = None
            min_dist = None
        else:
            dists = water.geometry.distance(facility)
            min_dist = float(dists.min())
            candidates = water[dists == min_dist]
            nearest_id = int(candidates["source_id"].min())

        results.append(
            {
                "source_id": sid,
                "geometry": facility,
                "green50_m2": green_area,
                "nearest_water_id": nearest_id,
                "water_dist_m": min_dist,
            }
        )

    out_gdf = gpd.GeoDataFrame(results, crs=OUTPUT_CRS)
    out_gdf = out_gdf[
        ["source_id", "geometry", "green50_m2", "nearest_water_id", "water_dist_m"]
    ]

    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", engine="pyogrio", index=False)


if __name__ == "__main__":
    main()