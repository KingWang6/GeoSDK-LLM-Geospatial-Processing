import os
import numpy as np
import geopandas as gpd
from shapely.strtree import STRtree


def main():
    streets_path = "inputs/resource_000.gpkg"
    offices_path = "inputs/resource_001.gpkg"
    out_path = "outputs/result.gpkg"

    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    # Load inputs
    streets = gpd.read_file(streets_path, engine="pyogrio")
    offices = gpd.read_file(offices_path, engine="pyogrio")

    # Ensure EPSG:32651
    streets = streets.to_crs("EPSG:32651")
    offices = offices.to_crs("EPSG:32651")

    # Keep only the source identifier and geometry
    streets = streets[["source_id", "geometry"]].copy()
    offices = offices[["source_id", "geometry"]].copy()

    # Normalize source_id to integer
    streets["source_id"] = streets["source_id"].astype(np.int64)
    offices["source_id"] = offices["source_id"].astype(np.int64)

    # Planar length in EPSG:32651 units
    streets["length_m"] = streets.geometry.length.astype(float)

    # Prepare nearest-office search
    office_geoms = offices.geometry.values
    office_ids = offices["source_id"].to_numpy()

    nearest_ids = np.empty(len(streets), dtype=np.int64)
    nearest_dists = np.empty(len(streets), dtype=float)

    if len(offices) == 0:
        nearest_ids.fill(-1)
        nearest_dists.fill(np.nan)
    else:
        tree = STRtree(office_geoms)
        indices, distances = tree.query_nearest(
            streets.geometry.values,
            return_distance=True,
            all_matches=True,
        )

        if indices.ndim == 1:
            # Fallback brute-force for unexpected 1-D result shape
            for i, geom in enumerate(streets.geometry.values):
                ds = np.array([geom.distance(g) for g in office_geoms])
                min_d = ds.min()
                tied = np.flatnonzero(ds == min_d)
                best = tied[np.argmin(office_ids[tied])]
                nearest_ids[i] = office_ids[best]
                nearest_dists[i] = min_d
        else:
            input_idx = indices[0]
            tree_idx = indices[1]
            for i in range(len(streets)):
                mask = input_idx == i
                cands = tree_idx[mask]
                dists = distances[mask]
                min_dist = dists.min()
                tied = cands[dists == min_dist]
                best = tied[np.argmin(office_ids[tied])]
                nearest_ids[i] = office_ids[best]
                nearest_dists[i] = min_dist

    streets["nearest_id"] = nearest_ids
    streets["nearest_distance"] = nearest_dists

    # Output only the required fields plus geometry
    out = streets[["source_id", "length_m", "nearest_id", "nearest_distance", "geometry"]]
    out.to_file(out_path, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()