import os
import numpy as np
import rasterio
from rasterio.features import shapes, rasterize
import geopandas as gpd
import pandas as pd
from shapely.geometry import shape, Polygon

INPUTS = {
    "img_may": "inputs/resource_000.tif",
    "img_nov": "inputs/resource_001.tif",
    "mask_pair": "inputs/resource_002.tif",
}
OUTPUT = "outputs/result.gpkg"


def read_band_named(src, name):
    desc = src.descriptions
    if desc:
        try:
            idx = desc.index(name)
            return src.read(idx + 1).astype(np.float64)
        except ValueError:
            pass
    for i in src.indexes:
        if src.tags(i).get("NAME") == name:
            return src.read(i).astype(np.float64)
    order = ["B3", "B4", "B8"]
    if name in order:
        return src.read(order.index(name) + 1).astype(np.float64)
    raise ValueError(f"Band {name} not found in {src.name}")


def compute_ndwi(b3, b8, nodata):
    valid = np.isfinite(b3) & np.isfinite(b8)
    if nodata is not None and not np.isnan(nodata):
        valid &= (b3 != nodata) & (b8 != nodata)
    denom = b3 + b8
    invalid = ~valid | (np.abs(denom) <= 1e-6)
    ndwi = np.full(b3.shape, np.nan, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndwi[~invalid] = (b3[~invalid] - b8[~invalid]) / denom[~invalid]
    return ndwi


def empty_result(crs):
    temp = gpd.GeoSeries(
        [Polygon([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])], crs=crs
    )
    empty_geom = temp.iloc[:0]
    return gpd.GeoDataFrame(
        {
            "patch_id": pd.Series(dtype="int64"),
            "pixel_count": pd.Series(dtype="int64"),
            "area_m2": pd.Series(dtype="float64"),
            "mean_delta_ndwi": pd.Series(dtype="float64"),
        },
        geometry=empty_geom,
        crs=crs,
    )


def write_result(gdf, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    gdf.to_file(path, driver="GPKG", layer="result", engine="pyogrio")


def main():
    with rasterio.open(INPUTS["img_may"]) as src_may, \
         rasterio.open(INPUTS["img_nov"]) as src_nov, \
         rasterio.open(INPUTS["mask_pair"]) as src_mask:

        crs = src_may.crs
        transform = src_may.transform
        shape2d = (src_may.height, src_may.width)
        pixel_area = abs(transform.a * transform.e)

        ndwi_may = compute_ndwi(
            read_band_named(src_may, "B3"),
            read_band_named(src_may, "B8"),
            src_may.nodata,
        )
        ndwi_nov = compute_ndwi(
            read_band_named(src_nov, "B3"),
            read_band_named(src_nov, "B8"),
            src_nov.nodata,
        )

        mask = src_mask.read(1)
        if not np.issubdtype(mask.dtype, np.integer):
            mask = mask.astype(np.int32)

        common_valid = (
            np.isfinite(ndwi_may)
            & np.isfinite(ndwi_nov)
            & (mask == 1)
        )

        target = common_valid & (ndwi_may <= 0.1) & (ndwi_nov > 0.1)

        delta = np.full(shape2d, np.nan, dtype=np.float64)
        delta[common_valid] = ndwi_nov[common_valid] - ndwi_may[common_valid]

    if not np.any(target):
        write_result(empty_result(crs), OUTPUT)
        return

    target_u8 = target.astype(np.uint8)

    geom_dicts = []
    geom_objs = []
    for geom, _ in shapes(
        target_u8, mask=target_u8, transform=transform, connectivity=4
    ):
        geom_dicts.append(geom)
        geom_objs.append(shape(geom))

    m = len(geom_objs)
    if m == 0:
        write_result(empty_result(crs), OUTPUT)
        return

    label_img = rasterize(
        [(g, i + 1) for i, g in enumerate(geom_dicts)],
        out_shape=shape2d,
        transform=transform,
        fill=0,
        dtype=np.int32,
        all_touched=False,
    )

    mask_label = label_img > 0
    labels_flat = label_img[mask_label]
    delta_flat = delta[mask_label]

    counts = np.bincount(labels_flat, minlength=m + 1)[1:]
    sums = np.bincount(labels_flat, weights=delta_flat, minlength=m + 1)[1:]
    means = sums / counts

    h, w = shape2d
    min_rows = np.full(m, h, dtype=np.int32)
    min_cols = np.full(m, w, dtype=np.int32)

    positions = np.argwhere(mask_label)
    labs = label_img[mask_label]
    for r, c, lab in zip(positions[:, 0], positions[:, 1], labs):
        idx = lab - 1
        if r < min_rows[idx]:
            min_rows[idx] = r
            min_cols[idx] = c
        elif r == min_rows[idx] and c < min_cols[idx]:
            min_cols[idx] = c

    valid_idx = np.nonzero(counts >= 8)[0]
    if valid_idx.size == 0:
        write_result(empty_result(crs), OUTPUT)
        return

    order = sorted(valid_idx, key=lambda i: (min_rows[i], min_cols[i]))

    records = []
    geoms = []
    for new_id, old_idx in enumerate(order, start=1):
        records.append(
            {
                "patch_id": int(new_id),
                "pixel_count": int(counts[old_idx]),
                "area_m2": float(counts[old_idx]) * pixel_area,
                "mean_delta_ndwi": float(means[old_idx]),
            }
        )
        geoms.append(geom_objs[old_idx])

    gdf = gpd.GeoDataFrame(records, geometry=geoms, crs=crs)
    gdf = gdf[
        ["patch_id", "pixel_count", "area_m2", "mean_delta_ndwi", "geometry"]
    ]
    write_result(gdf, OUTPUT)


if __name__ == "__main__":
    main()