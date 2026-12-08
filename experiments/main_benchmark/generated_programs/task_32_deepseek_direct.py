#!/usr/bin/env python3
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
import rasterio.features
from shapely.ops import unary_union

BUS_PATH = "inputs/resource_000.gpkg"
AOI_PATH = "inputs/resource_001.gpkg"
IMG_MAY_PATH = "inputs/resource_002.tif"
IMG_NOV_PATH = "inputs/resource_003.tif"
MASK_PATH = "inputs/resource_004.tif"
OUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def union_geometries(geoms):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return None
    return unary_union(geoms)


def buffer_geometry(geom, distance):
    try:
        return geom.buffer(distance, quad_segs=16)
    except TypeError:
        return geom.buffer(distance, resolution=16)


def band_index(src, name):
    descriptions = src.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions):
            if desc == name:
                return i + 1

    fallback = {"B3": 1, "B4": 2, "B8": 3}
    if name in fallback:
        return fallback[name]
    return int(name[1:])


def compute_ndvi(src):
    i4 = band_index(src, "B4")
    i8 = band_index(src, "B8")

    b4 = src.read(i4).astype(np.float64)
    b8 = src.read(i8).astype(np.float64)

    m4 = src.read_masks(i4) > 0
    m8 = src.read_masks(i8) > 0

    valid = m4 & m8 & np.isfinite(b4) & np.isfinite(b8)
    denom = b8 + b4
    valid &= np.abs(denom) > 1e-6

    ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
    np.divide(b8 - b4, denom, out=ndvi, where=valid)
    return ndvi, valid


def geometry_mask(geom, out_shape, transform):
    if geom is None or geom.is_empty:
        return np.zeros(out_shape, dtype=bool)

    burned = rasterio.features.rasterize(
        [(geom, 1)],
        out_shape=out_shape,
        transform=transform,
        fill=0,
        all_touched=False,
        dtype="uint8",
    )
    return burned.astype(bool)


def normalized_source_id(value, fallback):
    if value is None:
        return int(fallback)
    try:
        if pd.isna(value):
            return int(fallback)
    except Exception:
        pass

    if isinstance(value, (int, np.integer)):
        return int(value)

    try:
        fvalue = float(value)
        if np.isfinite(fvalue) and fvalue.is_integer():
            return int(fvalue)
    except Exception:
        pass

    return value


def main():
    bus = gpd.read_file(BUS_PATH, engine="pyogrio")
    aoi = gpd.read_file(AOI_PATH, engine="pyogrio")

    bus = bus.to_crs(TARGET_CRS)
    aoi = aoi.to_crs(TARGET_CRS)

    aoi_union = union_geometries(aoi.geometry.tolist())

    clipped_parts = {}
    order = []

    for pos, (_, row) in enumerate(bus.iterrows()):
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue

        sid = normalized_source_id(row.get("source_id", pos), pos)

        clipped = geom.intersection(aoi_union)
        if clipped is None or clipped.is_empty:
            continue
        if clipped.length <= 0:
            continue

        if sid not in clipped_parts:
            order.append(sid)
            clipped_parts[sid] = []
        clipped_parts[sid].append(clipped)

    with rasterio.open(IMG_MAY_PATH) as src_may, \
            rasterio.open(IMG_NOV_PATH) as src_nov, \
            rasterio.open(MASK_PATH) as src_mask:

        height = src_may.height
        width = src_may.width
        transform = src_may.transform

        if src_nov.height != height or src_nov.width != width:
            raise ValueError("May and November rasters do not share the same grid.")
        if src_mask.height != height or src_mask.width != width:
            raise ValueError("Mask raster does not share the same grid.")

        ndvi_may, valid_may = compute_ndvi(src_may)
        ndvi_nov, valid_nov = compute_ndvi(src_nov)

        mask_values = src_mask.read(1)
        mask_cond = np.isfinite(mask_values.astype(np.float64)) & (mask_values == 1)

    valid_pair = valid_may & valid_nov & mask_cond
    delta_ndvi = ndvi_nov - ndvi_may
    decrease = valid_pair & (delta_ndvi <= -0.2)

    out_rows = []
    for sid in order:
        line_geom = union_geometries(clipped_parts[sid])
        if line_geom is None or line_geom.is_empty or line_geom.length <= 0:
            continue

        zone = buffer_geometry(line_geom, 50.0)
        if aoi_union is not None:
            zone = zone.intersection(aoi_union)

        zoned = geometry_mask(zone, (height, width), transform)

        n_pair = int(np.count_nonzero(valid_pair & zoned))
        n_decrease = int(np.count_nonzero(decrease & zoned))
        decrease_ratio = (float(n_decrease) / float(n_pair)) if n_pair > 0 else np.nan

        out_rows.append({
            "source_id": sid,
            "n_pair": n_pair,
            "n_decrease": n_decrease,
            "decrease_ratio": decrease_ratio,
            "geometry": line_geom,
        })

    if out_rows:
        out = gpd.GeoDataFrame(out_rows, geometry="geometry", crs=TARGET_CRS)
        out = out[["source_id", "n_pair", "n_decrease", "decrease_ratio", "geometry"]]
        out["n_pair"] = out["n_pair"].astype("int64")
        out["n_decrease"] = out["n_decrease"].astype("int64")
        out["decrease_ratio"] = out["decrease_ratio"].astype("float64")
    else:
        out = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype="int64"),
                "n_pair": pd.Series([], dtype="int64"),
                "n_decrease": pd.Series([], dtype="int64"),
                "decrease_ratio": pd.Series([], dtype="float64"),
                "geometry": gpd.GeoSeries([], crs=TARGET_CRS),
            },
            geometry="geometry",
            crs=TARGET_CRS,
        )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    out.to_file(
        OUT_PATH,
        layer="result",
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )


if __name__ == "__main__":
    main()