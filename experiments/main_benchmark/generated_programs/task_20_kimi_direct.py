import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

TARGET_CRS = "EPSG:32650"
SAMPLE_DISTANCE = 25.0

INPUT_PATHS = {
    "campus_roads": "inputs/resource_000.gpkg",
    "campus": "inputs/resource_001.gpkg",
    "sports": "inputs/resource_002.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"


def load_reproject(path):
    return gpd.read_file(path, engine="pyogrio").to_crs(TARGET_CRS)


def sample_clipped_lines(lines_gdf, zones_union, distance):
    records = []
    for _, row in lines_gdf.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        source_id = int(row["source_id"])

        clipped = geom.intersection(zones_union)
        if clipped.is_empty:
            continue

        parts = []
        if clipped.geom_type == "LineString":
            parts.append(clipped)
        else:
            for g in getattr(clipped, "geoms", []):
                if g.geom_type == "LineString" and not g.is_empty:
                    parts.append(g)

        parts_with_chainage = []
        for part in parts:
            start_pt = Point(part.coords[0])
            start_chainage = geom.project(start_pt, normalized=False)
            parts_with_chainage.append((start_chainage, part))

        parts_with_chainage.sort(key=lambda x: x[0])

        for part_id, (_, part) in enumerate(parts_with_chainage):
            length = part.length
            if length <= 0:
                chainages = [0.0]
            else:
                chainages = [0.0]
                current = distance
                while current < length - 1e-9:
                    chainages.append(current)
                    current += distance
                if abs(chainages[-1] - length) > 1e-9:
                    chainages.append(length)

            for chainage in chainages:
                pt = part.interpolate(chainage)
                records.append(
                    {
                        "source_id": source_id,
                        "part_id": part_id,
                        "chainage_m": float(chainage),
                        "geometry": pt,
                    }
                )

    return records


def assign_nearest_facility(records, sports_gdf):
    sports_geoms = sports_gdf.geometry.values
    sports_ids = sports_gdf["source_id"].astype(int).to_numpy()

    for rec in records:
        pt = rec["geometry"]
        dists = np.array(
            [pt.distance(poly) for poly in sports_geoms], dtype=float
        )
        min_dist = float(np.min(dists))

        candidates = np.where(
            np.isclose(dists, min_dist, atol=1e-7, rtol=0)
        )[0]
        chosen = candidates[np.argmin(sports_ids[candidates])]

        rec["sport_id"] = int(sports_ids[chosen])
        rec["distance_m"] = min_dist

    return records


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    roads = load_reproject(INPUT_PATHS["campus_roads"])
    campus = load_reproject(INPUT_PATHS["campus"])
    sports = load_reproject(INPUT_PATHS["sports"])

    campus_union = campus.geometry.unary_union

    records = sample_clipped_lines(roads, campus_union, SAMPLE_DISTANCE)
    records = assign_nearest_facility(records, sports)

    if not records:
        gdf = gpd.GeoDataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "sport_id": pd.Series(dtype="int64"),
                "distance_m": pd.Series(dtype="float64"),
                "geometry": gpd.GeoSeries(dtype="geometry", crs=TARGET_CRS),
            },
            crs=TARGET_CRS,
        )
    else:
        gdf = gpd.GeoDataFrame(records, crs=TARGET_CRS)
        gdf = gdf[
            ["source_id", "part_id", "chainage_m", "sport_id", "distance_m", "geometry"]
        ]
        gdf["source_id"] = gdf["source_id"].astype(int)
        gdf["part_id"] = gdf["part_id"].astype(int)
        gdf["sport_id"] = gdf["sport_id"].astype(int)
        gdf["chainage_m"] = gdf["chainage_m"].astype(float)
        gdf["distance_m"] = gdf["distance_m"].astype(float)

    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()