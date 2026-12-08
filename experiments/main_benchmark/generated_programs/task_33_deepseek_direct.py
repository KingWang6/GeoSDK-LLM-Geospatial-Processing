import os

import numpy as np
import pandas as pd
import rasterio
import rasterio.features
import geopandas as gpd
from shapely.geometry import shape as geojson_shape
from shapely.ops import unary_union


IMG_PATH = "inputs/resource_000.tif"
MASK_PATH = "inputs/resource_001.tif"
OUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
MIN_PATCH_CELLS = 5
NDWI_THRESHOLD = 0.1
DENOM_EPS = 1e-6


def _norm_name(value):
    return str(value).strip().upper()


def find_band_index(ds, band_name, fallback):
    target = _norm_name(band_name)
    descriptions = ds.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions, start=1):
            if desc is None:
                continue
            norm = _norm_name(desc)
            parts = norm.replace("(", " ").replace(")", " ").split()
            if norm == target or target in parts:
                return i

    for i in range(1, ds.count + 1):
        tags = ds.tags(i)
        for key in ("BAND_NAME", "NAME", "BANDNAME"):
            if key in tags:
                norm = _norm_name(tags[key])
                parts = norm.replace("(", " ").replace(")", " ").split()
                if norm == target or target in parts:
                    return i

    return fallback


def label_four_connected(candidate, values):
    """Label 4-connected True cells, returning labels and component statistics."""
    height, width = candidate.shape
    labels = np.zeros((height, width), dtype=np.int32)
    components = []

    for row in range(height):
        row_mask = candidate[row]
        if not row_mask.any():
            continue

        columns = np.flatnonzero(row_mask)
        for col_raw in columns:
            col = int(col_raw)
            if labels[row, col] != 0:
                continue

            label = len(components) + 1
            first_index = row * width + col
            labels[row, col] = label
            stack = [first_index]

            count = 0
            total = 0.0

            while stack:
                index = stack.pop()
                r, c = divmod(index, width)

                count += 1
                total += values[r, c]

                if r > 0:
                    nr = r - 1
                    if candidate[nr, c] and labels[nr, c] == 0:
                        labels[nr, c] = label
                        stack.append(nr * width + c)

                if r + 1 < height:
                    nr = r + 1
                    if candidate[nr, c] and labels[nr, c] == 0:
                        labels[nr, c] = label
                        stack.append(nr * width + c)

                if c > 0:
                    nc = c - 1
                    if candidate[r, nc] and labels[r, nc] == 0:
                        labels[r, nc] = label
                        stack.append(r * width + nc)

                if c + 1 < width:
                    nc = c + 1
                    if candidate[r, nc] and labels[r, nc] == 0:
                        labels[r, nc] = label
                        stack.append(r * width + nc)

            components.append(
                {
                    "label": label,
                    "count": int(count),
                    "sum": float(total),
                    "first_index": int(first_index),
                }
            )

    return labels, components


def main():
    with rasterio.open(IMG_PATH) as src:
        b3_index = find_band_index(src, "B3", 1)
        b8_index = find_band_index(src, "B8", 3)

        b3 = src.read(b3_index).astype(np.float64)
        b8 = src.read(b8_index).astype(np.float64)

        transform = src.transform
        height = src.height
        width = src.width

    with rasterio.open(MASK_PATH) as mask_src:
        if mask_src.height != height or mask_src.width != width:
            raise ValueError("Image and mask dimensions do not match.")
        mask_array = mask_src.read(1)

    mask_valid = mask_array == 1

    denominator = b3 + b8
    valid_input = (
        mask_valid
        & np.isfinite(b3)
        & np.isfinite(b8)
        & (np.abs(denominator) > DENOM_EPS)
    )

    ndwi = np.full((height, width), np.nan, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        ndwi[valid_input] = (b3[valid_input] - b8[valid_input]) / denominator[valid_input]

    valid_index = valid_input & np.isfinite(ndwi)
    candidate = valid_index & (ndwi > NDWI_THRESHOLD)

    labels, components = label_four_connected(candidate, ndwi)

    retained = [comp for comp in components if comp["count"] >= MIN_PATCH_CELLS]
    retained.sort(key=lambda comp: comp["first_index"])

    label_lookup = np.zeros(len(components) + 1, dtype=np.int32)
    patch_to_component = {}

    for patch_id, component in enumerate(retained, start=1):
        label_lookup[component["label"]] = patch_id
        patch_to_component[patch_id] = component

    patch_labels = label_lookup[labels]
    patch_mask = patch_labels > 0

    geom_by_patch = {}
    if retained:
        for geom_json, value in rasterio.features.shapes(
            patch_labels,
            mask=patch_mask,
            connectivity=4,
            transform=transform,
        ):
            patch_id = int(round(float(value)))
            geom = geojson_shape(geom_json)

            if patch_id in geom_by_patch:
                geom_by_patch[patch_id] = unary_union([geom_by_patch[patch_id], geom])
            else:
                geom_by_patch[patch_id] = geom

    pixel_area = abs(transform.a * transform.e - transform.b * transform.d)

    records = []
    geometries = []

    for patch_id in range(1, len(retained) + 1):
        component = patch_to_component[patch_id]
        geom = geom_by_patch.get(patch_id)

        if geom is None:
            raise RuntimeError(f"Polygonization failed for patch_id {patch_id}.")

        count = int(component["count"])
        records.append(
            {
                "patch_id": patch_id,
                "pixel_count": count,
                "area_m2": float(count * pixel_area),
                "mean_ndwi": float(component["sum"] / count),
            }
        )
        geometries.append(geom)

    columns = ["patch_id", "pixel_count", "area_m2", "mean_ndwi"]

    if records:
        dataframe = pd.DataFrame(records, columns=columns)
    else:
        dataframe = pd.DataFrame(
            {
                "patch_id": pd.Series(dtype="int64"),
                "pixel_count": pd.Series(dtype="int64"),
                "area_m2": pd.Series(dtype="float64"),
                "mean_ndwi": pd.Series(dtype="float64"),
            }
        )

    output_gdf = gpd.GeoDataFrame(
        dataframe,
        geometry=geometries,
        crs=TARGET_CRS,
    )

    output_dir = os.path.dirname(OUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(OUT_PATH):
        os.remove(OUT_PATH)

    output_gdf.to_file(
        OUT_PATH,
        layer="water_patches",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()