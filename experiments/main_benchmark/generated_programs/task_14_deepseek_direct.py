import os

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
from shapely.ops import unary_union

IMG_MAY = "inputs/resource_000.tif"
IMG_NOV = "inputs/resource_001.tif"
MASK_PAIR = "inputs/resource_002.tif"
OUTPUT = "outputs/result.gpkg"


def get_band_index(ds, band_name):
    name = band_name.upper()
    descriptions = ds.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions, start=1):
            if desc and desc.strip().upper() == name:
                return i

    fallback = {"B3": 1, "B4": 2, "B8": 3}
    if name in fallback and ds.count >= fallback[name]:
        return fallback[name]

    raise ValueError(f"Band {band_name} not found in {ds.name}")


def read_masked_float(ds, band_name):
    idx = get_band_index(ds, band_name)
    arr = ds.read(idx, masked=True)
    if hasattr(arr, "filled"):
        return arr.astype(np.float64).filled(np.nan)
    return arr.astype(np.float64)


def compute_ndvi(b4, b8):
    valid = np.isfinite(b4) & np.isfinite(b8)
    denom = b8 + b4
    valid &= np.abs(denom) > 1e-6

    ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    valid &= np.isfinite(ndvi)
    return ndvi, valid


def label_four_connected(mask):
    height, width = mask.shape
    flat = np.asarray(mask, dtype=bool).ravel()
    labels_flat = np.zeros(flat.size, dtype=np.int32)
    seeds = []
    label = 0

    for seed_value in np.flatnonzero(flat):
        seed = int(seed_value)
        if labels_flat[seed] != 0:
            continue

        label += 1
        seeds.append((label, seed))
        labels_flat[seed] = label
        stack = [seed]

        while stack:
            p = stack.pop()
            r, c = divmod(p, width)

            if c > 0:
                q = p - 1
                if flat[q] and labels_flat[q] == 0:
                    labels_flat[q] = label
                    stack.append(q)

            if c + 1 < width:
                q = p + 1
                if flat[q] and labels_flat[q] == 0:
                    labels_flat[q] = label
                    stack.append(q)

            if r > 0:
                q = p - width
                if flat[q] and labels_flat[q] == 0:
                    labels_flat[q] = label
                    stack.append(q)

            if r + 1 < height:
                q = p + width
                if flat[q] and labels_flat[q] == 0:
                    labels_flat[q] = label
                    stack.append(q)

    return labels_flat.reshape(height, width), seeds


def main():
    with rasterio.open(IMG_MAY) as ds_may, \
            rasterio.open(IMG_NOV) as ds_nov, \
            rasterio.open(MASK_PAIR) as ds_mask:

        if ds_may.shape != ds_nov.shape or ds_may.shape != ds_mask.shape:
            raise ValueError("Input rasters must have the same shape")
        if ds_may.transform != ds_nov.transform or ds_may.transform != ds_mask.transform:
            raise ValueError("Input rasters must have the same transform")

        b4_may = read_masked_float(ds_may, "B4")
        b8_may = read_masked_float(ds_may, "B8")
        ndvi_may, valid_may = compute_ndvi(b4_may, b8_may)

        b4_nov = read_masked_float(ds_nov, "B4")
        b8_nov = read_masked_float(ds_nov, "B8")
        ndvi_nov, valid_nov = compute_ndvi(b4_nov, b8_nov)

        mask_arr = ds_mask.read(1, masked=False).astype(np.float64)
        mask_selected = mask_arr == 1.0

        delta = ndvi_nov - ndvi_may
        valid_delta = valid_may & valid_nov & mask_selected & np.isfinite(delta)
        target = valid_delta & (delta <= -0.15)

        transform = ds_may.transform
        crs = ds_may.crs if ds_may.crs is not None else "EPSG:32650"
        pixel_area = float(abs(transform.a * transform.e - transform.b * transform.d))

        labels, seeds = label_four_connected(target)
        n_labels = len(seeds)
        flat_labels = labels.ravel()

        pixel_counts = np.bincount(flat_labels, minlength=n_labels + 1)
        weights = np.where(valid_delta, delta, 0.0)
        sum_delta = np.bincount(
            flat_labels,
            weights=weights,
            minlength=n_labels + 1,
        )

        lookup = np.zeros(n_labels + 1, dtype=np.int32)
        records = []

        for old_label, _seed in seeds:
            count = int(pixel_counts[old_label])
            if count < 20:
                continue

            patch_id = len(records) + 1
            lookup[old_label] = patch_id
            records.append({
                "patch_id": patch_id,
                "pixel_count": count,
                "area_m2": count * pixel_area,
                "mean_delta_ndvi": float(sum_delta[old_label] / count),
            })

        patch_raster = lookup[labels]
        geometry_by_patch = {}

        if records:
            for geojson, value in shapes(
                    patch_raster,
                    mask=patch_raster > 0,
                    transform=transform,
                    connectivity=4):
                patch_id = int(round(float(value)))
                if patch_id <= 0:
                    continue

                geom = shape(geojson)
                if patch_id in geometry_by_patch:
                    geometry_by_patch[patch_id] = unary_union([
                        geometry_by_patch[patch_id],
                        geom,
                    ])
                else:
                    geometry_by_patch[patch_id] = geom

        out_records = []
        out_geometries = []

        for record in records:
            patch_id = record["patch_id"]
            if patch_id in geometry_by_patch:
                out_records.append(record)
                out_geometries.append(geometry_by_patch[patch_id])

        if out_records:
            gdf = gpd.GeoDataFrame(
                out_records,
                geometry=out_geometries,
                crs=crs,
            )
        else:
            gdf = gpd.GeoDataFrame(
                {
                    "patch_id": pd.Series([], dtype="int64"),
                    "pixel_count": pd.Series([], dtype="int64"),
                    "area_m2": pd.Series([], dtype="float64"),
                    "mean_delta_ndvi": pd.Series([], dtype="float64"),
                },
                geometry=gpd.GeoSeries([], crs=crs),
                crs=crs,
            )

        gdf = gdf[
            ["patch_id", "pixel_count", "area_m2", "mean_delta_ndvi", "geometry"]
        ]
        gdf = gdf.astype({
            "patch_id": "int64",
            "pixel_count": "int64",
            "area_m2": "float64",
            "mean_delta_ndvi": "float64",
        })

        output_dir = os.path.dirname(OUTPUT)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

        if os.path.exists(OUTPUT):
            os.remove(OUTPUT)

        gdf.to_file(
            OUTPUT,
            driver="GPKG",
            layer="patches",
            engine="pyogrio",
        )


if __name__ == "__main__":
    main()