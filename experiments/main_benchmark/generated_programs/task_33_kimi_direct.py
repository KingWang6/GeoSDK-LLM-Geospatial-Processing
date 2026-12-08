import os
import numpy as np
import pandas as pd
import rasterio
import rasterio.features
import geopandas as gpd
from shapely.geometry import shape


def band_index(src, name):
    """Return 1-based band index for a named band."""
    desc = src.descriptions
    if desc and name in desc:
        return desc.index(name) + 1
    for i in range(1, src.count + 1):
        if src.tags(i).get("NAME") == name or src.tags(i).get("BAND_NAME") == name:
            return i
    raise ValueError(f"Band '{name}' not found in {src.name}")


def read_band(path, name=None, idx=1):
    """Read a single band as float64, replacing nodata with NaN."""
    with rasterio.open(path) as src:
        band_idx = band_index(src, name) if name else idx
        arr = src.read(band_idx, masked=True)
        data = arr.data.astype(np.float64)
        if src.nodata is not None:
            data[arr.mask] = np.nan
        return data, src.transform, src.crs


def label_four_connected(binary):
    """Two-pass union-find 4-connected component labeling."""
    h, w = binary.shape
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
            parent[rb] = ra

    # First pass
    for r in range(h):
        for c in range(w):
            if not binary[r, c]:
                continue
            left = labels[r, c - 1] if c > 0 else 0
            top = labels[r - 1, c] if r > 0 else 0
            if left == 0 and top == 0:
                new_id = len(parent)
                parent.append(new_id)
                labels[r, c] = new_id
            elif left != 0 and top == 0:
                labels[r, c] = left
            elif left == 0 and top != 0:
                labels[r, c] = top
            else:
                labels[r, c] = left
                union(left, top)

    # Second pass: flatten to root labels
    for r in range(h):
        for c in range(w):
            if binary[r, c]:
                labels[r, c] = find(labels[r, c])

    return labels


def main():
    img_path = "inputs/resource_000.tif"
    mask_path = "inputs/resource_001.tif"
    out_path = "outputs/result.gpkg"

    # Load required bands and mask
    b3, transform, crs = read_band(img_path, name="B3")
    b8, _, _ = read_band(img_path, name="B8")
    mask_arr, _, _ = read_band(mask_path, idx=1)

    # Validity: mask == 1 and both used bands finite
    mask_valid = (mask_arr == 1)
    valid_input = np.isfinite(b3) & np.isfinite(b8) & mask_valid

    # NDWI = (B3 - B8) / (B3 + B8); invalid for tiny denominator or invalid input
    denom = b3 + b8
    ndwi = np.full_like(b3, np.nan, dtype=np.float64)
    ndwi_valid = valid_input & (np.abs(denom) > 1e-6)
    ndwi[ndwi_valid] = (b3[ndwi_valid] - b8[ndwi_valid]) / denom[ndwi_valid]

    # Water candidates: valid NDWI strictly greater than 0.1
    candidate = ndwi_valid & (ndwi > 0.1)

    # 4-connected component labeling
    labels = label_four_connected(candidate)

    # Component sizes and first-occurrence order (row-major = north-to-south, west-to-east)
    flat = labels.ravel()
    nz = flat > 0
    roots = flat[nz]
    positions = np.nonzero(nz)[0]
    order = np.argsort(positions, kind="mergesort")
    sorted_roots = roots[order]
    unique_roots, first_idx = np.unique(sorted_roots, return_index=True)
    root_order = sorted_roots[first_idx]

    unique_all, counts_all = np.unique(labels, return_counts=True)
    size_dict = dict(zip(unique_all, counts_all))

    # Keep components with at least 5 pixels, preserving first-occurrence order
    keep_roots = [r for r in root_order if size_dict.get(r, 0) >= 5]
    n_patches = len(keep_roots)

    if n_patches == 0:
        gdf = gpd.GeoDataFrame(
            {
                "patch_id": pd.Series(dtype="int64"),
                "pixel_count": pd.Series(dtype="int64"),
                "area_m2": pd.Series(dtype="float64"),
                "mean_ndwi": pd.Series(dtype="float64"),
                "geometry": gpd.GeoSeries(dtype="geometry"),
            },
            crs=crs,
        )
    else:
        max_label = int(labels.max())
        remap = np.zeros(max_label + 1, dtype=np.int32)
        for patch_id, root in enumerate(keep_roots, start=1):
            remap[root] = patch_id

        patch_labels = remap[labels]

        pixel_counts = np.bincount(
            patch_labels[candidate].ravel(), minlength=n_patches + 1
        )[1:]
        ndwi_sums = np.bincount(
            patch_labels[candidate].ravel(),
            weights=ndwi[candidate].ravel(),
            minlength=n_patches + 1,
        )[1:]
        mean_ndwi = ndwi_sums / pixel_counts

        # Polygonize retained patches (4-connected, holes preserved as interior rings)
        geom_map = {}
        for geom, val in rasterio.features.shapes(
            patch_labels.astype(np.int32), transform=transform, connectivity=4
        ):
            if val == 0:
                continue
            geom_map[int(val)] = shape(geom)

        records = []
        for patch_id in range(1, n_patches + 1):
            geom = geom_map.get(patch_id)
            if geom is None or geom.is_empty:
                continue
            count = int(pixel_counts[patch_id - 1])
            records.append(
                {
                    "patch_id": patch_id,
                    "pixel_count": count,
                    "area_m2": float(count) * 100.0,
                    "mean_ndwi": float(mean_ndwi[patch_id - 1]),
                    "geometry": geom,
                }
            )

        gdf = gpd.GeoDataFrame(records, columns=[
            "patch_id", "pixel_count", "area_m2", "mean_ndwi", "geometry"
        ], crs=crs)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    gdf.to_file(out_path, driver="GPKG", layer="water_patches", engine="pyogrio")


if __name__ == "__main__":
    main()