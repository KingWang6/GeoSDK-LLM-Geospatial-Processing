import os
import numpy as np
import geopandas as gpd

INPUT_NORTH = "inputs/resource_000.gpkg"
INPUT_SOUTH = "inputs/resource_001.gpkg"
OUTPUT = "outputs/result.gpkg"


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    north = gpd.read_file(INPUT_NORTH, engine="pyogrio")
    south = gpd.read_file(INPUT_SOUTH, engine="pyogrio")

    if north.crs is None:
        north = north.set_crs("EPSG:32649")
    if south.crs is None:
        south = south.set_crs("EPSG:32649")

    if not north.crs.equals(south.crs):
        south = south.to_crs(north.crs)

    north = north.copy()
    north["length_m"] = north.geometry.length

    north_geoms = north.geometry.values
    south_geoms = south.geometry.values
    south_ids = south["source_id"].to_numpy()

    n_north = len(north)
    n_south = len(south)

    if n_south == 0:
        north["nearest_id"] = None
        north["nearest_distance"] = np.nan
    else:
        dists = np.empty((n_north, n_south), dtype=float)
        for i, ng in enumerate(north_geoms):
            dists[i, :] = np.array([ng.distance(sg) for sg in south_geoms], dtype=float)

        min_d = dists.min(axis=1)
        nearest_ids = []
        tol = 1e-12
        for i in range(n_north):
            dmin = min_d[i]
            cand = np.flatnonzero(np.abs(dists[i] - dmin) <= tol)
            nearest_ids.append(min(south_ids[cand]))

        north["nearest_id"] = nearest_ids
        north["nearest_distance"] = min_d

    out = gpd.GeoDataFrame(
        {
            "source_id": north["source_id"],
            "length_m": north["length_m"],
            "nearest_id": north["nearest_id"],
            "nearest_distance": north["nearest_distance"],
            "geometry": north.geometry,
        },
        crs=north.crs,
    )

    out.to_file(OUTPUT, driver="GPKG", layer="result", engine="pyogrio", index=False)


if __name__ == "__main__":
    main()