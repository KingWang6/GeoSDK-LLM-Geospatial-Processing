import os
import numpy as np
import rasterio
import geopandas as gpd
from rasterio.features import shapes
from shapely.geometry import MultiPolygon
from shapely.ops import unary_union

INPUT_DSM = "inputs/resource_003.tif"
INPUT_MAY = "inputs/resource_000.tif"
INPUT_NOV = "inputs/resource_001.tif"
INPUT_MASK = "inputs/resource_002.tif"
OUTPUT = "outputs/result.gpkg"


def band_index(src, name, fallback_names):
    descs = src.descriptions
    if descs:
        for i, d in enumerate(descs):
            if d is not None and str(d).strip().lower() == name.lower():
                return i + 1
    for i, n in enumerate(fallback_names):
        if n.lower() == name.lower():
            return i + 1
    raise ValueError(f"Band {name!r} not found")


def read_ndvi(path):
    with rasterio.open(path) as src:
        fallback = ["B3", "B4", "B8"]
        i4 = band_index(src, "B4", fallback)
        i8 = band_index(src, "B8", fallback)
        b4_m = src.read(i4, masked=True)
        b8_m = src.read(i8, masked=True)
        transform = src.transform
        h = src.height
        w = src.width

    b4 = np.ma.filled(b4_m.astype(np.float64), np.nan)
    b8 = np.ma.filled(b8_m.astype(np.float64), np.nan)

    valid = (~np.ma.getmaskarray(b4_m)) & (~np.ma.getmaskarray(b8_m))
    valid = valid & np.isfinite(b4) & np.isfinite(b8)

    denom = b8 + b4
    good = valid & (np.abs(denom) > 1e-6)

    ndvi = np.full((h, w), np.nan, dtype=np.float64)
    ndvi[good] = (b8[good] - b4[good]) / denom[good]
    return ndvi, transform, h, w


def read_mask(path):
    with rasterio.open(path) as src:
        m_m = src.read(1, masked=True)
    m = np.ma.filled(m_m.astype(np.float64), np.nan)
    valid = (~np.ma.getmaskarray(m_m)) & np.isfinite(m) & (m > 0)
    return valid, m.shape


def to_blocks(arr, factor=3):
    h, w = arr.shape
    dh = h // factor
    dw = w // factor
    if dh * factor != h or dw * factor != w:
        raise ValueError("Raster dimensions are not divisible by the block factor")
    return (
        arr.reshape(dh, factor, dw, factor)
        .transpose(0, 2, 1, 3)
        .reshape(dh, dw, factor * factor)
    )


def main():
    ndvi_may, t_may, h_may, w_may = read_ndvi(INPUT_MAY)
    ndvi_nov, t_nov, h_nov, w_nov = read_ndvi(INPUT_NOV)
    mask_valid, mask_shape = read_mask(INPUT_MASK)

    if h_may != h_nov or w_may != w_nov:
        raise ValueError("May and November rasters do not share the same grid")
    if mask_shape != (h_may, w_may):
        raise ValueError("Mask raster does not match image grid")
    if (
        t_may.a, t_may.b, t_may.c, t_may.d, t_may.e, t_may.f
    ) != (
        t_nov.a, t_nov.b, t_nov.c, t_nov.d, t_nov.e, t_nov.f
    ):
        raise ValueError("May and November rasters do not share the same affine transform")

    with rasterio.open(INPUT_DSM) as src:
        dsm_m = src.read(1, masked=True)
        dsm = np.ma.filled(dsm_m.astype(np.float64), np.nan)
        dsm_valid = (~np.ma.getmaskarray(dsm_m)) & np.isfinite(dsm)
        dsm_transform = src.transform
        dsm_h = src.height
        dsm_w = src.width

    if h_may != dsm_h * 3 or w_may != dsm_w * 3:
        raise ValueError("10 m imagery is not a 3x3 refinement of the 30 m DSM grid")

    if (
        abs(t_may.a * 3 - dsm_transform.a) > 1e-9
        or abs(t_may.e * 3 - dsm_transform.e) > 1e-9
        or abs(t_may.c - dsm_transform.c) > 1e-9
        or abs(t_may.f - dsm_transform.f) > 1e-9
    ):
        raise ValueError("Raster origins/scales are not aligned with the DSM grid")

    valid_pair = mask_valid & np.isfinite(ndvi_may) & np.isfinite(ndvi_nov)

    valid_pair_blocks = to_blocks(valid_pair.astype(np.uint8), 3)
    count = valid_pair_blocks.sum(axis=2).astype(np.int64)
    valid_block = count >= 5

    may_vals = np.where(valid_pair, ndvi_may, 0.0)
    nov_vals = np.where(valid_pair, ndvi_nov, 0.0)
    may_sum = to_blocks(may_vals, 3).sum(axis=2)
    nov_sum = to_blocks(nov_vals, 3).sum(axis=2)

    block_may = np.full((dsm_h, dsm_w), np.nan, dtype=np.float64)
    block_nov = np.full((dsm_h, dsm_w), np.nan, dtype=np.float64)
    block_delta = np.full((dsm_h, dsm_w), np.nan, dtype=np.float64)

    block_may[valid_block] = may_sum[valid_block] / count[valid_block]
    block_nov[valid_block] = nov_sum[valid_block] / count[valid_block]
    block_delta[valid_block] = block_nov[valid_block] - block_may[valid_block]

    labels = np.zeros((dsm_h, dsm_w), dtype=np.int32)
    labels[dsm_valid & (dsm < 50.0)] = 1
    labels[dsm_valid & (dsm >= 50.0) & (dsm < 100.0)] = 2
    labels[dsm_valid & (dsm >= 100.0) & (dsm < 150.0)] = 3
    labels[dsm_valid & (dsm >= 150.0)] = 4

    geoms_by_band = {1: [], 2: [], 3: [], 4: []}
    for geom, value in shapes(
        labels.astype(np.int32),
        mask=dsm_valid,
        transform=dsm_transform,
        connectivity=4,
    ):
        b = int(value)
        if b in geoms_by_band:
            geoms_by_band[b].append(geom)

    band_geoms = {}
    for b in (1, 2, 3, 4):
        if geoms_by_band[b]:
            band_geoms[b] = unary_union(geoms_by_band[b])
        else:
            band_geoms[b] = MultiPolygon()

    records = []
    for b in (1, 2, 3, 4):
        band_mask = (labels == b) & dsm_valid
        n_dsm = int(np.count_nonzero(band_mask))

        valid_block_in_band = band_mask & valid_block
        n_pair30 = int(np.count_nonzero(valid_block_in_band))

        if n_pair30 > 0:
            may_mean = float(np.mean(block_may[valid_block_in_band]))
            nov_mean = float(np.mean(block_nov[valid_block_in_band]))
            delta_mean = float(np.mean(block_delta[valid_block_in_band]))
        else:
            may_mean = np.nan
            nov_mean = np.nan
            delta_mean = np.nan

        records.append(
            {
                "elev_band": b,
                "n_dsm": n_dsm,
                "n_pair30": n_pair30,
                "may_ndvi_mean": may_mean,
                "nov_ndvi_mean": nov_mean,
                "delta_ndvi_mean": delta_mean,
                "geometry": band_geoms[b],
            }
        )

    gdf = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:32650")
    gdf = gdf[
        [
            "elev_band",
            "n_dsm",
            "n_pair30",
            "may_ndvi_mean",
            "nov_ndvi_mean",
            "delta_ndvi_mean",
            "geometry",
        ]
    ]
    gdf["elev_band"] = gdf["elev_band"].astype("int64")
    gdf["n_dsm"] = gdf["n_dsm"].astype("int64")
    gdf["n_pair30"] = gdf["n_pair30"].astype("int64")
    gdf["may_ndvi_mean"] = gdf["may_ndvi_mean"].astype("float64")
    gdf["nov_ndvi_mean"] = gdf["nov_ndvi_mean"].astype("float64")
    gdf["delta_ndvi_mean"] = gdf["delta_ndvi_mean"].astype("float64")

    os.makedirs(os.path.dirname(OUTPUT) or ".", exist_ok=True)
    if os.path.exists(OUTPUT):
        os.remove(OUTPUT)

    gdf.to_file(OUTPUT, layer="result", driver="GPKG", index=False, engine="pyogrio")


if __name__ == "__main__":
    main()