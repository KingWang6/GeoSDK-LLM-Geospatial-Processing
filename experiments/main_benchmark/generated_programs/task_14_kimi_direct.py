import os
import numpy as np
import rasterio
import rasterio.features
import geopandas as gpd
import pandas as pd
from shapely.geometry import shape

INPUT_MAY = "inputs/resource_000.tif"
INPUT_NOV = "inputs/resource_001.tif"
INPUT_MASK = "inputs/resource_002.tif"
OUTPUT = "outputs/result.gpkg"


def read_valid_band(src, band_idx):
    data = src.read(band_idx).astype(np.float64)
    mask = src.read_masks(band_idx).astype(bool)
    nodata = src.nodatavals[band_idx - 1] if src.nodatavals else None
    finite = np.isfinite(data)
    if nodata is not None:
        valid = mask & finite & (data != nodata)
    else:
        valid = mask & finite
    data[~valid] = np.nan
    return data, valid


def compute_ndvi(b3, b4, b8, b3_valid, b4_valid, b8_valid):
    valid_band = b3_valid & b4_valid & b8_valid
    denom = b8 + b4
    valid = valid_band & (np.abs(denom) > 1e-6)
    ndvi = np.full(b3.shape, np.nan, dtype=np.float64)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


def label_components_four_connected(target, width, height):
    n = width * height
    parent = np.arange(n, dtype=np.int64)
    size = np.ones(n, dtype=np.int64)
    target_flat = target.ravel()

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra = find(a)
        rb = find(b)
        if ra == rb:
            return
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]

    indices = np.where(target_flat)[0]
    for idx in indices:
        r = idx // width
        c = idx % width
        # right neighbor
        if c + 1 < width:
            nidx = idx + 1
            if target_flat[nidx]:
                union(idx, nidx)
        # down neighbor
        if r + 1 < height:
            nidx = idx + width
            if target_flat[nidx]:
                union(idx, nidx)

    # path compress
    roots = np.array([find(i) for i in indices], dtype=np.int64)

    root_info = {}
    for idx, root in zip(indices, roots):
        r = idx // width
        c = idx % width
        if root not in root_info:
            root_info[root] = [r, c, 1]
        else:
            info = root_info[root]
            if r < info[0] or (r == info[0] and c < info[1]):
                info[0] = r
                info[1] = c
            info[2] += 1

    # filter min 20 cells, sort by northmost then westmost first pixel
    filtered = [
        (root, info[0], info[1], info[2])
        for root, info in root_info.items()
        if info[2] >= 20
    ]
    filtered.sort(key=lambda x: (x[1], x[2]))
    n_comp = len(filtered)

    root_to_label = {root: (i + 1) for i, (root, _, _, _) in enumerate(filtered)}

    labels_flat = np.zeros(n, dtype=np.int32)
    for idx, root in zip(indices, roots):
        lbl = root_to_label.get(root, 0)
        if lbl:
            labels_flat[idx] = lbl

    labels = labels_flat.reshape(target.shape)
    counts = np.array([cnt for _, _, _, cnt in filtered], dtype=np.int64)
    return labels, n_comp, counts


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    with rasterio.open(INPUT_MAY) as src_may, \
         rasterio.open(INPUT_NOV) as src_nov, \
         rasterio.open(INPUT_MASK) as src_mask:

        b3_may, v3_may = read_valid_band(src_may, 1)
        b4_may, v4_may = read_valid_band(src_may, 2)
        b8_may, v8_may = read_valid_band(src_may, 3)

        b3_nov, v3_nov = read_valid_band(src_nov, 1)
        b4_nov, v4_nov = read_valid_band(src_nov, 2)
        b8_nov, v8_nov = read_valid_band(src_nov, 3)

        mask_data, mask_valid = read_valid_band(src_mask, 1)
        mask_ok = mask_valid & (mask_data == 1)

        ndvi_may, ndvi_may_valid = compute_ndvi(b3_may, b4_may, b8_may, v3_may, v4_may, v8_may)
        ndvi_nov, ndvi_nov_valid = compute_ndvi(b3_nov, b4_nov, b8_nov, v3_nov, v4_nov, v8_nov)

        common_valid = ndvi_may_valid & ndvi_nov_valid & mask_ok

        delta = np.full(ndvi_may.shape, np.nan, dtype=np.float64)
        delta[common_valid] = ndvi_nov[common_valid] - ndvi_may[common_valid]

        target = common_valid & (delta <= -0.15)

        height, width = target.shape
        transform = src_may.transform

    labels, n_comp, counts = label_components_four_connected(target, width, height)

    if n_comp == 0:
        gdf = gpd.GeoDataFrame(
            {
                "patch_id": pd.Series([], dtype="int64"),
                "pixel_count": pd.Series([], dtype="int64"),
                "area_m2": pd.Series([], dtype="float64"),
                "mean_delta_ndvi": pd.Series([], dtype="float64"),
            },
            geometry=gpd.GeoSeries([], dtype=object),
            crs="EPSG:32650",
        )
    else:
        labels_flat = labels.ravel()
        delta_flat = delta.ravel()
        sums = np.bincount(labels_flat, weights=delta_flat, minlength=n_comp + 1)
        means = sums[1:] / counts

        shapes_iter = rasterio.features.shapes(
            labels,
            mask=(labels > 0),
            transform=transform,
            connectivity=4,
        )
        geom_by_label = {}
        for geom, val in shapes_iter:
            geom_by_label[int(val)] = shape(geom)

        geoms = [geom_by_label[i] for i in range(1, n_comp + 1)]

        gdf = gpd.GeoDataFrame(
            {
                "patch_id": np.arange(1, n_comp + 1, dtype=np.int64),
                "pixel_count": counts.astype(np.int64),
                "area_m2": (counts.astype(np.float64) * 100.0),
                "mean_delta_ndvi": means.astype(np.float64),
            },
            geometry=geoms,
            crs="EPSG:32650",
        )

    gdf.to_file(OUTPUT, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()