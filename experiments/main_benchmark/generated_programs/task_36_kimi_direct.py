import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask
from shapely.ops import unary_union
from shapely.geometry import mapping

INPUTS = {
    "bus_routes": "inputs/resource_000.gpkg",
    "aoi_nj": "inputs/resource_004.gpkg",
    "img_may": "inputs/resource_001.tif",
    "img_nov": "inputs/resource_002.tif",
    "mask_pair": "inputs/resource_003.tif",
}
OUTPUT = "outputs/result.gpkg"
WORK_CRS = "EPSG:32650"
BUFFER_DIST = 50.0
QUAD_SEGS = 16
DENOM_EPS = 1e-6


def band_index(dataset, name):
    descs = dataset.descriptions
    if descs:
        for i, d in enumerate(descs, start=1):
            if d == name:
                return i
    for i in dataset.indexes:
        tags = dataset.tags(i)
        if tags.get("NAME") == name or tags.get("BandName") == name:
            return i
    raise ValueError(f"Band '{name}' not found in {dataset.name}")


def read_band_float(dataset, bidx):
    arr = dataset.read(bidx, masked=True)
    data = arr.astype(np.float64)
    if np.ma.is_masked(arr):
        data[arr.mask] = np.nan
    return data


def compute_ndvi(b3, b4, b8):
    denom = b8 + b4
    valid = (
        np.isfinite(b3)
        & np.isfinite(b4)
        & np.isfinite(b8)
        & (np.abs(denom) > DENOM_EPS)
    )
    ndvi = np.full_like(b3, np.nan, dtype=np.float64)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi


def main():
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

    routes = gpd.read_file(INPUTS["bus_routes"])
    aoi = gpd.read_file(INPUTS["aoi_nj"])

    routes = routes.to_crs(WORK_CRS)
    aoi = aoi.to_crs(WORK_CRS)
    aoi_union = aoi.unary_union

    clipped = gpd.clip(routes, aoi_union)
    clipped = clipped[~clipped.geometry.is_empty & (clipped.geometry.length > 0.0)]

    if clipped.empty:
        empty_geom = gpd.GeoSeries([], crs=WORK_CRS)
        empty = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype=object),
                "inside_length_m": pd.Series([], dtype=np.float64),
                "corridor_m2": pd.Series([], dtype=np.float64),
                "n_pair": pd.Series([], dtype=np.int64),
                "may_mean": pd.Series([], dtype=np.float64),
                "nov_mean": pd.Series([], dtype=np.float64),
                "delta_mean": pd.Series([], dtype=np.float64),
            },
            geometry=empty_geom,
        )
        empty = empty[
            [
                "source_id",
                "geometry",
                "inside_length_m",
                "corridor_m2",
                "n_pair",
                "may_mean",
                "nov_mean",
                "delta_mean",
            ]
        ]
        empty.to_file(OUTPUT, driver="GPKG", engine="pyogrio")
        return

    rows = []
    for sid, group in clipped.groupby("source_id", sort=True):
        line_geom = unary_union(group.geometry.tolist())
        if line_geom.is_empty or line_geom.length == 0.0:
            continue

        inside_length = line_geom.length
        corridor = line_geom.buffer(BUFFER_DIST, quad_segs=QUAD_SEGS)
        corridor = corridor.intersection(aoi_union)

        rows.append(
            {
                "source_id": sid,
                "geometry": line_geom,
                "inside_length_m": inside_length,
                "corridor_m2": corridor.area if not corridor.is_empty else 0.0,
                "corridor_geom": corridor,
            }
        )

    if not rows:
        empty_geom = gpd.GeoSeries([], crs=WORK_CRS)
        empty = gpd.GeoDataFrame(
            {
                "source_id": pd.Series([], dtype=object),
                "inside_length_m": pd.Series([], dtype=np.float64),
                "corridor_m2": pd.Series([], dtype=np.float64),
                "n_pair": pd.Series([], dtype=np.int64),
                "may_mean": pd.Series([], dtype=np.float64),
                "nov_mean": pd.Series([], dtype=np.float64),
                "delta_mean": pd.Series([], dtype=np.float64),
            },
            geometry=empty_geom,
        )
        empty = empty[
            [
                "source_id",
                "geometry",
                "inside_length_m",
                "corridor_m2",
                "n_pair",
                "may_mean",
                "nov_mean",
                "delta_mean",
            ]
        ]
        empty.to_file(OUTPUT, driver="GPKG", engine="pyogrio")
        return

    with rasterio.open(INPUTS["img_may"]) as ds_may, \
         rasterio.open(INPUTS["img_nov"]) as ds_nov, \
         rasterio.open(INPUTS["mask_pair"]) as ds_mask:

        b3_may = read_band_float(ds_may, band_index(ds_may, "B3"))
        b4_may = read_band_float(ds_may, band_index(ds_may, "B4"))
        b8_may = read_band_float(ds_may, band_index(ds_may, "B8"))
        ndvi_may = compute_ndvi(b3_may, b4_may, b8_may)

        b3_nov = read_band_float(ds_nov, band_index(ds_nov, "B3"))
        b4_nov = read_band_float(ds_nov, band_index(ds_nov, "B4"))
        b8_nov = read_band_float(ds_nov, band_index(ds_nov, "B8"))
        ndvi_nov = compute_ndvi(b3_nov, b4_nov, b8_nov)

        mask_arr = ds_mask.read(1, masked=True)
        pair = mask_arr.astype(np.float64)
        if np.ma.is_masked(mask_arr):
            pair[mask_arr.mask] = np.nan
        pair_valid = pair == 1.0

        common = pair_valid & np.isfinite(ndvi_may) & np.isfinite(ndvi_nov)
        delta = np.full_like(ndvi_may, np.nan, dtype=np.float64)
        delta[common] = ndvi_nov[common] - ndvi_may[common]

        transform = ds_mask.transform
        shape = (ds_mask.height, ds_mask.width)

        for r in rows:
            corridor = r["corridor_geom"]
            if corridor.is_empty:
                r["n_pair"] = 0
                r["may_mean"] = None
                r["nov_mean"] = None
                r["delta_mean"] = None
                continue

            geom_mask = geometry_mask(
                [mapping(corridor)],
                transform=transform,
                invert=True,
                out_shape=shape,
                all_touched=False,
            )
            sel = common & geom_mask
            n = int(np.count_nonzero(sel))
            r["n_pair"] = n
            if n > 0:
                r["may_mean"] = float(np.nanmean(ndvi_may[sel]))
                r["nov_mean"] = float(np.nanmean(ndvi_nov[sel]))
                r["delta_mean"] = float(np.nanmean(delta[sel]))
            else:
                r["may_mean"] = None
                r["nov_mean"] = None
                r["delta_mean"] = None

    df = pd.DataFrame(rows)
    df = df.drop(columns=["corridor_geom"])
    gdf = gpd.GeoDataFrame(df, geometry="geometry", crs=WORK_CRS)
    gdf = gdf[
        [
            "source_id",
            "geometry",
            "inside_length_m",
            "corridor_m2",
            "n_pair",
            "may_mean",
            "nov_mean",
            "delta_mean",
        ]
    ]
    gdf = gdf.sort_values("source_id").reset_index(drop=True)
    gdf.to_file(OUTPUT, driver="GPKG", engine="pyogrio")


if __name__ == "__main__":
    main()