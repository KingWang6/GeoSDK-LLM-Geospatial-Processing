import os
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
from shapely.ops import unary_union
import geopandas as gpd

IMG_MAY = "inputs/resource_000.tif"
IMG_NOV = "inputs/resource_001.tif"
MASK_PAIR = "inputs/resource_002.tif"
OUTPUT = "outputs/result.gpkg"


def get_band_index(src, name, fallback):
    desc = src.descriptions
    if desc is not None:
        for i, d in enumerate(desc):
            if d == name:
                return i + 1
    return fallback


def read_band_float(src, idx):
    ma = src.read(idx, masked=True)
    data = ma.astype(np.float64).filled(np.nan)
    valid = (~np.ma.getmaskarray(ma)) & np.isfinite(data)
    return data, valid


def compute_ndvi(b4, b8, valid_b4, valid_b8):
    valid = valid_b4 & valid_b8
    denom = b8 + b4
    valid = valid & (np.abs(denom) > 1e-6)
    ndvi = np.full(b8.shape, np.nan, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        np.divide(b8 - b4, denom, out=ndvi, where=valid)
    ndvi[~valid] = np.nan
    return ndvi, valid


with rasterio.open(IMG_MAY) as src:
    b4_idx = get_band_index(src, "B4", 2)
    b8_idx = get_band_index(src, "B8", 3)
    b4_may, v4_may = read_band_float(src, b4_idx)
    b8_may, v8_may = read_band_float(src, b8_idx)
    transform = src.transform
    height = src.height
    width = src.width

with rasterio.open(IMG_NOV) as src:
    b4_idx = get_band_index(src, "B4", 2)
    b8_idx = get_band_index(src, "B8", 3)
    b4_nov, v4_nov = read_band_float(src, b4_idx)
    b8_nov, v8_nov = read_band_float(src, b8_idx)

with rasterio.open(MASK_PAIR) as src:
    mask_idx = get_band_index(src, "both_dates_valid_1", 1)
    mask_data = src.read(mask_idx, masked=False).astype(np.float64)
    mask_cond = np.isfinite(mask_data) & (mask_data == 1.0)

ndvi_may, valid_may = compute_ndvi(b4_may, b8_may, v4_may, v8_may)
ndvi_nov, valid_nov = compute_ndvi(b4_nov, b8_nov, v4_nov, v8_nov)

common_valid = valid_may & valid_nov & mask_cond

delta = np.full(ndvi_may.shape, np.nan, dtype=np.float64)
with np.errstate(invalid="ignore"):
    np.subtract(ndvi_nov, ndvi_may, out=delta, where=common_valid)
delta[~common_valid] = np.nan

target = common_valid & (ndvi_may >= 0.4) & (ndvi_nov >= 0.4)

labels = np.zeros((height, width), dtype=np.int32)
components = []
label_id = 0

for r in range(height):
    row_target = target[r]
    if not row_target.any():
        continue

    candidate_cols = np.nonzero(row_target & (labels[r] == 0))[0]
    for c_np in candidate_cols:
        c = int(c_np)
        if not target[r, c] or labels[r, c] != 0:
            continue

        label_id += 1
        first_r = r
        first_c = c
        count = 0
        sum_delta = 0.0

        stack = [r * width + c]
        labels[r, c] = label_id

        while stack:
            pos = stack.pop()
            rr, cc = divmod(pos, width)
            count += 1
            sum_delta += float(delta[rr, cc])

            if rr > 0:
                nr, nc = rr - 1, cc
                if target[nr, nc] and labels[nr, nc] == 0:
                    labels[nr, nc] = label_id
                    stack.append(nr * width + nc)

            if rr + 1 < height:
                nr, nc = rr + 1, cc
                if target[nr, nc] and labels[nr, nc] == 0:
                    labels[nr, nc] = label_id
                    stack.append(nr * width + nc)

            if cc > 0:
                nr, nc = rr, cc - 1
                if target[nr, nc] and labels[nr, nc] == 0:
                    labels[nr, nc] = label_id
                    stack.append(nr * width + nc)

            if cc + 1 < width:
                nr, nc = rr, cc + 1
                if target[nr, nc] and labels[nr, nc] == 0:
                    labels[nr, nc] = label_id
                    stack.append(nr * width + nc)

        components.append({
            "label": label_id,
            "pixel_count": count,
            "sum_delta": sum_delta,
            "first_r": first_r,
            "first_c": first_c,
        })

selected = [comp for comp in components if comp["pixel_count"] >= 20]
selected.sort(key=lambda x: (x["first_r"], x["first_c"]))

for i, comp in enumerate(selected, start=1):
    comp["patch_id"] = i

geom_by_label = {}

if selected:
    selected_labels = {comp["label"] for comp in selected}

    for geom_dict, value in shapes(
        labels,
        mask=(labels > 0),
        transform=transform,
        connectivity=4,
    ):
        label = int(value)
        if label not in selected_labels:
            continue

        geom = shape(geom_dict)
        if label in geom_by_label:
            geom_by_label[label] = unary_union([geom_by_label[label], geom])
        else:
            geom_by_label[label] = geom

records = []
geoms = []

for comp in selected:
    geom = geom_by_label.get(comp["label"])

    if geom is None:
        parts = [
            shape(g)
            for g, v in shapes(
                labels,
                mask=(labels == comp["label"]),
                transform=transform,
                connectivity=4,
            )
        ]
        if parts:
            geom = unary_union(parts)
        else:
            continue

    pc = int(comp["pixel_count"])
    records.append({
        "patch_id": int(comp["patch_id"]),
        "pixel_count": pc,
        "area_m2": float(pc * 100.0),
        "mean_delta_ndvi": float(comp["sum_delta"] / pc),
    })
    geoms.append(geom)

if records:
    gdf = gpd.GeoDataFrame(records, geometry=geoms, crs="EPSG:32650")
else:
    gdf = gpd.GeoDataFrame(
        {
            "patch_id": pd.Series(dtype="int64"),
            "pixel_count": pd.Series(dtype="int64"),
            "area_m2": pd.Series(dtype="float64"),
            "mean_delta_ndvi": pd.Series(dtype="float64"),
        },
        geometry=[],
        crs="EPSG:32650",
    )

gdf = gdf[["patch_id", "pixel_count", "area_m2", "mean_delta_ndvi", "geometry"]]

out_dir = os.path.dirname(OUTPUT)
if out_dir:
    os.makedirs(out_dir, exist_ok=True)

if os.path.exists(OUTPUT):
    os.remove(OUTPUT)

gdf.to_file(OUTPUT, driver="GPKG", layer="result", index=False)