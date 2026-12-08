import os
import numpy as np
import pandas as pd
import geopandas as gpd
import pyogrio
from shapely.strtree import STRtree

INPUT_NORTH = "inputs/resource_000.gpkg"
INPUT_SOUTH = "inputs/resource_001.gpkg"
OUTPUT = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32649"


def first_layer_name(path):
    layers = pyogrio.list_layers(path)
    if layers is None or len(layers) == 0:
        raise ValueError(f"No layers found in {path}")
    if getattr(layers, "ndim", 1) == 2:
        return str(layers[0, 0])
    return str(layers[0])


def read_first_layer(path):
    layer = first_layer_name(path)
    return gpd.read_file(path, layer=layer)


def ensure_target_crs(gdf):
    if gdf.crs is None:
        return gdf.set_crs(TARGET_CRS)
    try:
        current = gdf.crs.to_string()
    except Exception:
        current = str(gdf.crs)
    if current.upper() == TARGET_CRS.upper():
        return gdf
    return gdf.to_crs(TARGET_CRS)


def compute_nearest(north_geoms, south_geoms, south_source_ids):
    n = len(north_geoms)
    nearest_ids = [None] * n
    nearest_distances = [np.nan] * n

    valid_south_indices = [
        i for i, g in enumerate(south_geoms)
        if g is not None and not g.is_empty
    ]

    if not valid_south_indices:
        return nearest_ids, nearest_distances

    tree_geoms = [south_geoms[i] for i in valid_south_indices]
    tree = STRtree(tree_geoms)

    for ni, geom in enumerate(north_geoms):
        if geom is None or geom.is_empty:
            continue

        candidates = set()
        used_nearest_all = False

        # Shapely 2.1+ can return all equidistant nearest geometries.
        if hasattr(tree, "nearest_all"):
            try:
                nearest_positions = np.asarray(tree.nearest_all(geom)).ravel()
                if nearest_positions.size > 0 and nearest_positions[0] >= 0:
                    for p in nearest_positions:
                        p = int(p)
                        if 0 <= p < len(valid_south_indices):
                            candidates.add(valid_south_indices[p])
                    used_nearest_all = True
            except Exception:
                used_nearest_all = False

        if not used_nearest_all:
            pos = None
            try:
                pos = tree.nearest(geom)
                if isinstance(pos, (list, tuple, np.ndarray)):
                    pos_arr = np.asarray(pos).ravel()
                    pos = int(pos_arr[0]) if pos_arr.size else None
                elif pos is not None:
                    pos = int(pos)
            except Exception:
                pos = None

            if pos is None or pos < 0 or pos >= len(valid_south_indices):
                candidates.update(valid_south_indices)
            else:
                orig_idx = valid_south_indices[pos]
                candidates.add(orig_idx)

                try:
                    base_distance = float(geom.distance(south_geoms[orig_idx]))
                except Exception:
                    base_distance = 0.0
                if not np.isfinite(base_distance):
                    base_distance = 0.0

                eps = max(1e-9, abs(base_distance) * 1e-3)
                query_succeeded = False

                try:
                    hits = tree.query(
                        geom,
                        predicate="dwithin",
                        distance=base_distance + eps,
                    )
                    for h in np.asarray(hits).ravel():
                        h = int(h)
                        if 0 <= h < len(valid_south_indices):
                            candidates.add(valid_south_indices[h])
                    query_succeeded = True
                except Exception:
                    query_succeeded = False

                if not query_succeeded:
                    try:
                        buffer_eps = max(1e-7, abs(base_distance) * 0.05)
                        buf = geom.buffer(
                            base_distance + buffer_eps,
                            quad_segs=64,
                        )
                        if buf is not None and not buf.is_empty:
                            hits = tree.query(buf)
                            for h in np.asarray(hits).ravel():
                                h = int(h)
                                if 0 <= h < len(valid_south_indices):
                                    candidates.add(valid_south_indices[h])
                    except Exception:
                        candidates.update(valid_south_indices)

        candidate_pairs = []
        for idx in candidates:
            sg = south_geoms[idx]
            if sg is None or sg.is_empty:
                continue
            try:
                dist = float(geom.distance(sg))
            except Exception:
                continue
            if np.isfinite(dist):
                candidate_pairs.append((dist, int(south_source_ids[idx])))

        if not candidate_pairs:
            continue

        min_distance = min(d for d, _ in candidate_pairs)
        tie_tol = max(1e-12, abs(min_distance) * 1e-12)

        tied = [
            (d, sid)
            for d, sid in candidate_pairs
            if d <= min_distance + tie_tol
        ]
        if not tied:
            closest = min(candidate_pairs, key=lambda x: x[0])
            tied = [(min_distance, closest[1])]

        # Tie-break by smaller source_id.
        chosen = min(tied, key=lambda x: (x[1], x[0]))

        nearest_ids[ni] = int(chosen[1])
        nearest_distances[ni] = float(min_distance)

    return nearest_ids, nearest_distances


def main():
    north = read_first_layer(INPUT_NORTH).reset_index(drop=True)
    south = read_first_layer(INPUT_SOUTH).reset_index(drop=True)

    north = ensure_target_crs(north)
    south = ensure_target_crs(south)

    north_geoms = list(north.geometry)
    south_geoms = list(south.geometry)

    # Vector inputs are assigned source_id by source row number, 1-based.
    north_source_ids = np.arange(1, len(north_geoms) + 1, dtype=np.int64)
    south_source_ids = np.arange(1, len(south_geoms) + 1, dtype=np.int64)

    length_m = np.array(
        [
            0.0 if g is None or g.is_empty else float(g.length)
            for g in north_geoms
        ],
        dtype=np.float64,
    )

    nearest_ids, nearest_distances = compute_nearest(
        north_geoms,
        south_geoms,
        south_source_ids,
    )

    nearest_distances = np.asarray(nearest_distances, dtype=np.float64)

    if all(v is not None for v in nearest_ids):
        nearest_id_values = np.asarray(
            [int(v) for v in nearest_ids],
            dtype=np.int64,
        )
    else:
        nearest_id_values = pd.array(nearest_ids, dtype="Int64")

    out = gpd.GeoDataFrame(
        {
            "source_id": north_source_ids,
            "length_m": length_m,
            "nearest_id": nearest_id_values,
            "nearest_distance": nearest_distances,
        },
        geometry=north_geoms,
        crs=TARGET_CRS,
    )

    out = out[
        [
            "source_id",
            "length_m",
            "nearest_id",
            "nearest_distance",
            "geometry",
        ]
    ]

    os.makedirs(os.path.dirname(OUTPUT) or ".", exist_ok=True)
    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)

    try:
        out.to_file(
            OUTPUT,
            layer="result",
            driver="GPKG",
            index=False,
        )
    except Exception:
        # Fallback for environments that cannot write pandas nullable Int64
        # directly to GeoPackage. This path is only relevant when nearest_id
        # contains missing values.
        if str(out["nearest_id"].dtype) == "Int64":
            out_fallback = out.copy()
            out_fallback["nearest_id"] = out_fallback["nearest_id"].astype(
                "float64"
            )
            if os.path.exists(OUTPUT):
                os.remove(OUTPUT)
            out_fallback.to_file(
                OUTPUT,
                layer="result",
                driver="GPKG",
                index=False,
            )
        else:
            raise


if __name__ == "__main__":
    main()