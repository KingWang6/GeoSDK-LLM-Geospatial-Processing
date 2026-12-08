import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.strtree import STRtree


def _query_indices(tree, geom, geom_id_map):
    """Return integer indices from a Shapely STRtree query."""
    res = tree.query(geom)
    if len(res) == 0:
        return np.asarray([], dtype=np.int64)

    first = res[0]
    if isinstance(first, (int, np.integer)):
        return np.asarray(res, dtype=np.int64)

    # Shapely 1.x compatibility: query returns geometry objects.
    return np.asarray([geom_id_map[id(g)] for g in res], dtype=np.int64)


def _id_series(values, name, reference=None):
    """Build a GeoPackage-friendly id column, preserving numeric ids when possible."""
    s = pd.Series(values, name=name)

    if reference is not None:
        dt = reference.dtype
        if pd.api.types.is_integer_dtype(dt):
            return s.astype("Int64")
        if pd.api.types.is_float_dtype(dt):
            return s.astype("Float64")
        if pd.api.types.is_bool_dtype(dt):
            return s.astype("boolean")

    non_null = s.dropna()
    if len(non_null) == 0:
        return s

    try:
        conv = pd.to_numeric(non_null)
        if np.all((conv % 1) == 0):
            out = [pd.NA if pd.isna(v) else int(v) for v in s]
            return pd.Series(out, name=name, dtype="Int64")
        out = [pd.NA if pd.isna(v) else float(v) for v in s]
        return pd.Series(out, name=name, dtype="Float64")
    except Exception:
        pass

    try:
        return s.astype("string")
    except Exception:
        return s


def main():
    metro_path = "inputs/resource_000.gpkg"
    bus_path = "inputs/resource_001.gpkg"
    out_path = "outputs/result.gpkg"

    metro = gpd.read_file(metro_path)
    bus = gpd.read_file(bus_path)

    metro_proj = metro.to_crs(epsg=32650)
    bus_proj = bus.to_crs(epsg=32650)

    if "source_id" not in metro_proj.columns:
        metro_proj["source_id"] = np.arange(len(metro_proj), dtype=np.int64)

    if "source_id" not in bus_proj.columns:
        bus_proj["source_id"] = np.arange(len(bus_proj), dtype=np.int64)

    if "xy_id" not in bus_proj.columns:
        coord_to_id = {}
        xy_ids = []
        for geom in bus.geometry:
            if geom is None or geom.is_empty:
                key = (None, None)
            else:
                key = (float(geom.x), float(geom.y))
            if key not in coord_to_id:
                coord_to_id[key] = len(coord_to_id)
            xy_ids.append(coord_to_id[key])
        bus_proj["xy_id"] = xy_ids

    n_metro = len(metro_proj)
    bus500_records = np.zeros(n_metro, dtype=np.int64)
    bus500_unique_xy = np.zeros(n_metro, dtype=np.int64)
    nearest_bus_id = [None] * n_metro
    nearest_bus_m = np.full(n_metro, np.nan, dtype=float)

    bus_geoms = bus_proj.geometry.values
    bus_source_ids = bus_proj["source_id"].values
    bus_xy_ids = bus_proj["xy_id"].values

    if len(bus_geoms) > 0:
        bus_x = np.asarray([g.x for g in bus_geoms], dtype=float)
        bus_y = np.asarray([g.y for g in bus_geoms], dtype=float)
        geom_id_map = {id(g): i for i, g in enumerate(bus_geoms)}
        bus_tree = STRtree(bus_geoms)
        have_nearest = hasattr(bus_tree, "nearest")
    else:
        bus_x = np.asarray([], dtype=float)
        bus_y = np.asarray([], dtype=float)
        geom_id_map = {}
        bus_tree = None
        have_nearest = False

    for i, geom in enumerate(metro_proj.geometry.values):
        if geom is None or geom.is_empty:
            continue

        mx = float(geom.x)
        my = float(geom.y)

        if bus_tree is None:
            continue

        # Count bus records within 500 m planar distance.
        cand = _query_indices(bus_tree, geom.buffer(500.0), geom_id_map)
        if cand.size > 0:
            dx = bus_x[cand] - mx
            dy = bus_y[cand] - my
            dists = np.hypot(dx, dy)
            within = cand[dists <= 500.0 + 1e-9]
            bus500_records[i] = int(within.size)
            if within.size > 0:
                bus500_unique_xy[i] = len(set(bus_xy_ids[within].tolist()))

        # Find nearest bus stop in the full bus stop set.
        if have_nearest:
            ni = bus_tree.nearest(geom)
            if isinstance(ni, (int, np.integer)):
                nearest_idx = int(ni)
            else:
                nearest_idx = geom_id_map[id(ni)]
            d0 = float(np.hypot(bus_x[nearest_idx] - mx, bus_y[nearest_idx] - my))
        else:
            d_all = np.hypot(bus_x - mx, bus_y - my)
            if d_all.size == 0:
                continue
            d0 = float(d_all.min())
            nearest_idx = int(np.argmin(d_all))

        cand = _query_indices(bus_tree, geom.buffer(d0 + 1e-6), geom_id_map)
        if cand.size == 0:
            cand = np.asarray([nearest_idx], dtype=np.int64)

        dx = bus_x[cand] - mx
        dy = bus_y[cand] - my
        d = np.hypot(dx, dy)
        min_d = float(d.min())

        # Ties: choose the smallest source_id.
        tie = cand[d <= min_d + 1e-7]
        sids = bus_source_ids[tie]
        try:
            chosen_pos = int(np.argmin(sids))
        except TypeError:
            chosen_pos = int(np.argmin([str(v) for v in sids]))

        chosen_idx = int(tie[chosen_pos])
        nearest_bus_id[i] = bus_source_ids[chosen_idx]
        nearest_bus_m[i] = float(np.hypot(bus_x[chosen_idx] - mx, bus_y[chosen_idx] - my))

    source_series = _id_series(
        metro_proj["source_id"].values,
        "source_id",
        reference=metro_proj["source_id"],
    )
    nearest_bus_id_series = _id_series(
        nearest_bus_id,
        "nearest_bus_id",
        reference=bus_proj["source_id"],
    )
    nearest_bus_m_series = pd.Series(nearest_bus_m, name="nearest_bus_m")
    if nearest_bus_m_series.isna().any():
        nearest_bus_m_series = nearest_bus_m_series.astype("Float64")
    else:
        nearest_bus_m_series = nearest_bus_m_series.astype("float64")

    out = gpd.GeoDataFrame(
        {
            "source_id": source_series,
            "bus500_records": pd.Series(bus500_records, name="bus500_records", dtype="int64"),
            "bus500_unique_xy": pd.Series(bus500_unique_xy, name="bus500_unique_xy", dtype="int64"),
            "nearest_bus_id": nearest_bus_id_series,
            "nearest_bus_m": nearest_bus_m_series,
        },
        geometry=metro_proj.geometry.values,
        crs="EPSG:32650",
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)
    out.to_file(out_path, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()