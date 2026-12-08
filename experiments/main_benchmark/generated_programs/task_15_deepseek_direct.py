import os

import numpy as np
import pandas as pd
import rasterio
import rasterio.features
import geopandas as gpd
from shapely.geometry import shape
from shapely.ops import unary_union
import pyogrio


FALLBACK_BANDS = {"B3": 1, "B4": 2, "B8": 3}


def _band_index(src, band_name):
    target = band_name.upper()

    descriptions = src.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions, start=1):
            if desc is not None and str(desc).strip().upper() == target:
                return i

    for i in range(1, src.count + 1):
        tags = src.tags(i)
        for key, value in tags.items():
            if key.lower() in ("name", "band_name", "band"):
                if str(value).strip().upper() == target:
                    return i

    if target in FALLBACK_BANDS and FALLBACK_BANDS[target] <= src.count:
        return FALLBACK_BANDS[target]

    raise ValueError("Band {} not found".format(band_name))


def read_ndwi(path):
    with rasterio.open(path) as src:
        i3 = _band_index(src, "B3")
        i8 = _band_index(src, "B8")

        b3 = src.read(i3, masked=False).astype(np.float64)
        b8 = src.read(i8, masked=False).astype(np.float64)

        valid = (src.read_masks(i3) > 0) & (src.read_masks(i8) > 0)
        valid = valid & np.isfinite(b3) & np.isfinite(b8)

        denom = b3 + b8
        good = valid & (np.abs(denom) > 1e-6)

        ndwi = np.full(b3.shape, np.nan, dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            np.divide(b3 - b8, denom, out=ndwi, where=good)

        finite = np.isfinite(ndwi)
        valid_ndwi = good & finite
        ndwi[~valid_ndwi] = np.nan

        return ndwi, valid_ndwi, src.transform, src.shape, src.crs


def label_components_4(mask):
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    parent = [0]

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra = find(a)
        rb = find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    for r in range(h):
        row_mask = mask[r]
        row_labels = labels[r]
        prev_labels = labels[r - 1] if r > 0 else None

        for c in range(w):
            if not row_mask[c]:
                continue

            left = row_labels[c - 1] if c > 0 else 0
            up = prev_labels[c] if r > 0 else 0

            if left and up:
                row_labels[c] = left if left <= up else up
                union(left, up)
            elif left:
                row_labels[c] = left
            elif up:
                row_labels[c] = up
            else:
                new_label = len(parent)
                parent.append(new_label)
                row_labels[c] = new_label

    root_for_label = np.arange(len(parent), dtype=np.int32)
    for i in range(1, len(parent)):
        root_for_label[i] = find(i)

    return root_for_label[labels]


def main():
    img_may = "inputs/resource_000.tif"
    img_nov = "inputs/resource_001.tif"
    mask_pair = "inputs/resource_002.tif"
    out_path = "outputs/result.gpkg"

    ndwi_may, valid_may, transform, shape_may, _ = read_ndwi(img_may)
    ndwi_nov, valid_nov, transform_nov, shape_nov, _ = read_ndwi(img_nov)

    with rasterio.open(mask_pair) as src:
        mask_arr = src.read(1, masked=False)
        mask_valid = src.read_masks(1) > 0
        mask_ok = mask_valid & np.isfinite(mask_arr) & (mask_arr == 1)
        shape_mask = src.shape
        transform_mask = src.transform

    if shape_may != shape_nov or shape_may != shape_mask:
        raise ValueError("Input rasters must share the same grid shape")
    if transform != transform_nov or transform != transform_mask:
        raise ValueError("Input rasters must share the same affine transform")

    common_valid = valid_may & valid_nov & mask_ok
    target = common_valid & (ndwi_may <= 0.1) & (ndwi_nov > 0.1)

    delta = np.full(ndwi_may.shape, np.nan, dtype=np.float64)
    delta[common_valid] = ndwi_nov[common_valid] - ndwi_may[common_valid]
    target = target & np.isfinite(delta)

    labels = label_components_4(target)
    rr, cc = np.nonzero(target)

    if rr.size == 0:
        unique_roots = np.array([], dtype=np.int32)
        counts = np.array([], dtype=np.int64)
        sum_delta = np.array([], dtype=np.float64)
    else:
        comp = labels[rr, cc]
        unique_roots, first_idx, counts = np.unique(
            comp, return_index=True, return_counts=True
        )

        first_rr = rr[first_idx]
        first_cc = cc[first_idx]
        delta_vals = delta[rr, cc]

        maxroot = int(comp.max())
        sums_all = np.bincount(
            comp, weights=delta_vals, minlength=maxroot + 1
        )
        sum_delta = sums_all[unique_roots]

        keep = counts >= 8
        unique_roots = unique_roots[keep]
        counts = counts[keep]
        sum_delta = sum_delta[keep]
        first_rr = first_rr[keep]
        first_cc = first_cc[keep]

        order = np.lexsort((first_cc, first_rr))
        unique_roots = unique_roots[order]
        counts = counts[order]
        sum_delta = sum_delta[order]

    if unique_roots.size > 0:
        max_label = int(labels.max()) if labels.size else 0
        mapping = np.zeros(max_label + 1, dtype=np.int32)
        mapping[unique_roots] = np.arange(
            1, unique_roots.size + 1, dtype=np.int32
        )
        final_labels = mapping[labels]
    else:
        final_labels = np.zeros_like(labels)

    geom_by_pid = {}
    if unique_roots.size > 0:
        for geom_dict, value in rasterio.features.shapes(
            final_labels.astype(np.int32),
            mask=(final_labels > 0),
            transform=transform,
            connectivity=4,
        ):
            pid = int(value)
            geom = shape(geom_dict)
            if pid in geom_by_pid:
                geom_by_pid[pid] = unary_union([geom_by_pid[pid], geom])
            else:
                geom_by_pid[pid] = geom

    pixel_area = abs(
        transform.a * transform.e - transform.b * transform.d
    )

    rows = []
    for i in range(unique_roots.size):
        pid = i + 1
        geom = geom_by_pid.get(pid)
        if geom is None:
            continue

        count = int(counts[i])
        mean_delta = float(sum_delta[i] / count) if count > 0 else None

        rows.append(
            {
                "patch_id": pid,
                "pixel_count": count,
                "area_m2": float(count * pixel_area),
                "mean_delta_ndwi": mean_delta,
                "geometry": geom,
            }
        )

    columns = [
        "patch_id",
        "pixel_count",
        "area_m2",
        "mean_delta_ndwi",
        "geometry",
    ]

    if rows:
        gdf = gpd.GeoDataFrame(
            rows,
            columns=columns,
            geometry="geometry",
            crs="EPSG:32650",
        )
    else:
        gdf = gpd.GeoDataFrame(
            {
                "patch_id": pd.Series(dtype="int64"),
                "pixel_count": pd.Series(dtype="int64"),
                "area_m2": pd.Series(dtype="float64"),
                "mean_delta_ndwi": pd.Series(dtype="float64"),
            },
            geometry=gpd.GeoSeries([], crs="EPSG:32650"),
            crs="EPSG:32650",
        )
        gdf = gdf[columns]

    gdf = gdf[columns]

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    pyogrio.write_dataframe(
        gdf,
        out_path,
        layer="result",
        driver="GPKG",
    )


if __name__ == "__main__":
    main()