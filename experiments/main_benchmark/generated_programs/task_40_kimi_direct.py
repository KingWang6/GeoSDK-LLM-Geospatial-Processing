import os
import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape, Polygon
from shapely.ops import unary_union

INPUTS = {
    "dsm_nj": "inputs/resource_003.tif",
    "img_may": "inputs/resource_000.tif",
    "img_nov": "inputs/resource_001.tif",
    "mask_pair": "inputs/resource_002.tif",
}
OUTPUT = "outputs/result.gpkg"


def band_index(src, name):
    desc = src.descriptions
    if desc:
        for i, d in enumerate(desc, start=1):
            if d == name:
                return i
    fallback = {"B3": 1, "B4": 2, "B8": 3}
    return fallback[name]


def read_band_array(path, band_name):
    with rasterio.open(path) as src:
        idx = band_index(src, band_name)
        return src.read(idx, masked=True).filled(np.nan).astype(np.float64)


def compute_ndvi(b8, b4):
    denom = b8 + b4
    valid = np.isfinite(b8) & np.isfinite(b4) & (np.abs(denom) > 1e-6)
    ndvi = np.full_like(b8, np.nan, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    with rasterio.open(INPUTS["dsm_nj"]) as src:
        dsm = src.read(1, masked=True).filled(np.nan).astype(np.float64)
        dsm_transform = src.transform
        dsm_crs = src.crs

    valid_dsm = np.isfinite(dsm)
    elev_band = np.zeros(dsm.shape, dtype=np.uint8)
    elev_band[valid_dsm & (dsm < 50)] = 1
    elev_band[valid_dsm & (dsm >= 50) & (dsm < 100)] = 2
    elev_band[valid_dsm & (dsm >= 100) & (dsm < 150)] = 3
    elev_band[valid_dsm & (dsm >= 150)] = 4

    b4_may = read_band_array(INPUTS["img_may"], "B4")
    b8_may = read_band_array(INPUTS["img_may"], "B8")
    b4_nov = read_band_array(INPUTS["img_nov"], "B4")
    b8_nov = read_band_array(INPUTS["img_nov"], "B8")

    ndvi_may, valid_may = compute_ndvi(b8_may, b4_may)
    ndvi_nov, valid_nov = compute_ndvi(b8_nov, b4_nov)

    with rasterio.open(INPUTS["mask_pair"]) as src:
        mask_arr = src.read(1, masked=True)
        mask_valid = (~mask_arr.mask) & (mask_arr.data == 1)

    assert ndvi_may.shape == (dsm.shape[0] * 3, dsm.shape[1] * 3)
    assert ndvi_nov.shape == ndvi_may.shape
    assert mask_valid.shape == ndvi_may.shape

    pair_valid = valid_may & valid_nov & mask_valid

    H, W = dsm.shape
    pv = pair_valid.reshape(H, 3, W, 3)
    counts = pv.sum(axis=(1, 3))
    valid_block = counts >= 5

    def block_mean(arr):
        summed = np.where(pair_valid, arr, 0.0).reshape(H, 3, W, 3).sum(axis=(1, 3))
        mean = np.full((H, W), np.nan, dtype=np.float64)
        mean[valid_block] = summed[valid_block] / counts[valid_block]
        return mean

    may30 = block_mean(ndvi_may)
    nov30 = block_mean(ndvi_nov)
    delta30 = nov30 - may30

    geom_by_band = {}
    for geom, val in shapes(elev_band, mask=elev_band > 0, transform=dsm_transform):
        band = int(val)
        geom_by_band.setdefault(band, []).append(shape(geom))

    rows = []
    for band in (1, 2, 3, 4):
        geoms = geom_by_band.get(band, [])
        union = unary_union(geoms) if geoms else Polygon()

        n_dsm = int(np.sum(elev_band == band))
        band_blocks = (elev_band == band) & valid_block
        n_pair30 = int(np.sum(band_blocks))

        if n_pair30 > 0:
            may_mean = float(np.nanmean(may30[band_blocks]))
            nov_mean = float(np.nanmean(nov30[band_blocks]))
            delta_mean = float(np.nanmean(delta30[band_blocks]))
        else:
            may_mean = np.nan
            nov_mean = np.nan
            delta_mean = np.nan

        rows.append(
            {
                "elev_band": band,
                "n_dsm": n_dsm,
                "n_pair30": n_pair30,
                "may_ndvi_mean": may_mean,
                "nov_ndvi_mean": nov_mean,
                "delta_ndvi_mean": delta_mean,
                "geometry": union,
            }
        )

    gdf = gpd.GeoDataFrame(
        rows,
        columns=[
            "elev_band",
            "n_dsm",
            "n_pair30",
            "may_ndvi_mean",
            "nov_ndvi_mean",
            "delta_ndvi_mean",
            "geometry",
        ],
        crs=dsm_crs,
    )
    gdf.to_file(OUTPUT, driver="GPKG", layer="elev_bands")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()