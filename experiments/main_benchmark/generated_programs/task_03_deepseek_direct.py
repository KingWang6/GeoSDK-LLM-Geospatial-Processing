#!/usr/bin/env python3
import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon
from shapely.ops import unary_union

try:
    from shapely.validation import make_valid
except Exception:
    make_valid = None


def _make_valid(geom):
    if geom is None:
        return Polygon()
    if geom.is_empty:
        return Polygon()
    if not geom.is_valid and make_valid is not None:
        try:
            geom = make_valid(geom)
        except Exception:
            pass
    return geom


def read_vector(path):
    return gpd.read_file(path)


def main():
    district = read_vector("inputs/resource_000.gpkg")
    metro = read_vector("inputs/resource_001.gpkg")

    if district.crs is None:
        district = district.set_crs("EPSG:4326")
    if metro.crs is None:
        metro = metro.set_crs("EPSG:4326")

    district = district.to_crs("EPSG:32650")
    metro = metro.to_crs("EPSG:32650")

    if "source_id" not in metro.columns:
        metro = metro.copy()
        metro["source_id"] = np.arange(len(metro), dtype=np.int64)
    source_ids = metro["source_id"].to_numpy()

    district_parts = []
    for geom in district.geometry:
        if geom is None or geom.is_empty:
            continue
        district_parts.append(_make_valid(geom))

    if district_parts:
        district_union = unary_union(district_parts)
    else:
        district_union = Polygon()
    district_union = _make_valid(district_union)

    clipped = []
    for point in metro.geometry:
        if point is None or point.is_empty:
            clipped.append(Polygon())
            continue

        try:
            buffered = point.buffer(1000.0)
        except Exception:
            clipped.append(Polygon())
            continue

        if district_union is None or district_union.is_empty:
            clipped.append(Polygon())
            continue

        try:
            intersected = buffered.intersection(district_union)
        except Exception:
            try:
                intersected = _make_valid(buffered).intersection(
                    _make_valid(district_union)
                )
            except Exception:
                intersected = Polygon()

        if intersected is None:
            intersected = Polygon()
        if intersected.is_empty:
            intersected = Polygon()

        clipped.append(intersected)

    n = len(clipped)

    total_m2 = np.zeros(n, dtype=float)
    for i, geom in enumerate(clipped):
        if geom is not None and not geom.is_empty:
            total_m2[i] = float(geom.area)

    overlap_m2 = np.zeros(n, dtype=float)
    exclusive_m2 = np.zeros(n, dtype=float)

    for i, geom in enumerate(clipped):
        if geom is None or geom.is_empty:
            continue

        others = []
        for j, other in enumerate(clipped):
            if j == i:
                continue
            if other is None or other.is_empty:
                continue
            others.append(other)

        if not others:
            exclusive_m2[i] = total_m2[i]
            continue

        try:
            other_union = unary_union(others)
        except Exception:
            other_union = unary_union([_make_valid(g) for g in others])

        if other_union is None or other_union.is_empty:
            exclusive_m2[i] = total_m2[i]
            continue

        try:
            intersection = geom.intersection(other_union)
            overlap = float(intersection.area) if intersection is not None else 0.0
        except Exception:
            overlap = 0.0
        overlap_m2[i] = max(0.0, overlap)

        try:
            difference = geom.difference(other_union)
            exclusive = (
                float(difference.area)
                if difference is not None
                else max(0.0, total_m2[i] - overlap)
            )
        except Exception:
            exclusive = max(0.0, total_m2[i] - overlap)
        exclusive_m2[i] = max(0.0, exclusive)

    out = gpd.GeoDataFrame(
        {
            "source_id": source_ids,
            "total_m2": total_m2,
            "overlap_m2": overlap_m2,
            "exclusive_m2": exclusive_m2,
        },
        geometry=clipped,
        crs="EPSG:32650",
    )

    out_path = "outputs/result.gpkg"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    out.to_file(
        out_path,
        layer="result",
        driver="GPKG",
        index=False,
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()