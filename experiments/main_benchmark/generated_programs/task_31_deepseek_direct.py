import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask
from shapely.geometry import mapping
from shapely.ops import unary_union
from shapely.prepared import prep


METRO_PATH = "inputs/resource_000.gpkg"
AOI_PATH = "inputs/resource_001.gpkg"
MAY_PATH = "inputs/resource_002.tif"
NOV_PATH = "inputs/resource_003.tif"
MASK_PATH = "inputs/resource_004.tif"
DSM_PATH = "inputs/resource_005.tif"
OUTPUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"


def find_band_index(ds, name):
    descriptions = ds.descriptions
    if descriptions:
        target = name.strip().lower()
        for i, desc in enumerate(descriptions, start=1):
            if desc is not None and desc.strip().lower() == target:
                return i

    fallback = {
        "B3": 1,
        "B4": 2,
        "B8": 3,
        "Elevation": 1,
        "both_dates_valid_1": 1,
    }
    key = name.strip()
    if key in fallback and fallback[key] <= ds.count:
        return fallback[key]

    raise ValueError(f"Cannot find band {name!r} in raster")


def read_band_array_mask(ds, name):
    idx = find_band_index(ds, name)
    ma = ds.read(idx, masked=True)
    mask = np.ma.getmaskarray(ma)

    data = np.asarray(ma.data, dtype=np.float64).copy()
    data[mask] = np.nan

    valid = (~mask) & np.isfinite(data)

    nodata = ds.nodata
    if nodata is not None and np.isfinite(nodata):
        valid &= np.isfinite(data) & (data != nodata)

    return data, valid


def compute_ndvi(ds):
    b4, b4_valid = read_band_array_mask(ds, "B4")
    b8, b8_valid = read_band_array_mask(ds, "B8")

    denom = b8 + b4
    numer = b8 - b4

    valid = (
        b4_valid
        & b8_valid
        & np.isfinite(denom)
        & (np.abs(denom) > 1e-6)
        & np.isfinite(numer)
    )

    ndvi = np.full(denom.shape, np.nan, dtype=np.float64)
    if np.any(valid):
        ndvi[valid] = numer[valid] / denom[valid]

    valid &= np.isfinite(ndvi)
    return ndvi, valid


def buffer_geometry(geom, distance):
    try:
        return geom.buffer(distance, quad_segs=16)
    except TypeError:
        return geom.buffer(distance, resolution=16)


def zonal_center_stats(geom, values, valid, transform):
    if geom is None or geom.is_empty:
        return 0, None

    out_shape = values.shape
    center_mask = geometry_mask(
        [mapping(geom)],
        out_shape=out_shape,
        transform=transform,
        invert=True,
        all_touched=False,
    )

    support = center_mask & valid
    n = int(np.count_nonzero(support))

    if n == 0:
        return 0, None

    mean_value = float(np.mean(values[support]))
    return n, mean_value


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    metro = gpd.read_file(METRO_PATH).to_crs(TARGET_CRS)
    aoi = gpd.read_file(AOI_PATH).to_crs(TARGET_CRS)

    aoi_geoms = [g for g in aoi.geometry.values if g is not None and not g.is_empty]
    if not aoi_geoms:
        aoi_union = None
    else:
        aoi_union = unary_union(aoi_geoms)

    selected_stations = []
    if aoi_union is not None and not aoi_union.is_empty:
        prepared_aoi = prep(aoi_union)

        for source_id, geom in enumerate(metro.geometry.values):
            if geom is None or geom.is_empty:
                continue
            if prepared_aoi.contains(geom):
                selected_stations.append((source_id, geom))

    with rasterio.open(MAY_PATH) as ds_may:
        ndvi_may, valid_may = compute_ndvi(ds_may)
        transform10 = ds_may.transform
        shape10 = (ds_may.height, ds_may.width)

    with rasterio.open(NOV_PATH) as ds_nov:
        ndvi_nov, valid_nov = compute_ndvi(ds_nov)
        if ds_nov.shape != shape10 or ds_nov.transform != transform10:
            raise ValueError("May and November rasters are not on the same grid")

    with rasterio.open(MASK_PATH) as ds_mask:
        mask_data = ds_mask.read(1, masked=False)
        pair_valid = np.asarray(mask_data) == 1
        if ds_mask.shape != shape10 or ds_mask.transform != transform10:
            raise ValueError("mask_pair raster is not on the same grid as imagery rasters")

    valid_pair_ndvi = valid_may & valid_nov & pair_valid
    delta_ndvi = ndvi_nov - ndvi_may
    valid_pair_ndvi &= np.isfinite(delta_ndvi)

    with rasterio.open(DSM_PATH) as ds_dsm:
        elevation, valid_elevation = read_band_array_mask(ds_dsm, "Elevation")
        transform30 = ds_dsm.transform
        shape30 = (ds_dsm.height, ds_dsm.width)

    records = []

    if aoi_union is not None and not aoi_union.is_empty:
        for source_id, point in selected_stations:
            inner0 = buffer_geometry(point, 0.0)
            buffer250 = buffer_geometry(point, 250.0)
            buffer750 = buffer_geometry(point, 750.0)

            if inner0.is_empty:
                ring1_raw = buffer250
            else:
                ring1_raw = buffer250.difference(inner0)

            ring2_raw = buffer750.difference(buffer250)

            for ring_id, raw_ring in ((1, ring1_raw), (2, ring2_raw)):
                clipped_ring = raw_ring.intersection(aoi_union)

                n_ndvi10, delta_mean = zonal_center_stats(
                    clipped_ring, delta_ndvi, valid_pair_ndvi, transform10
                )
                n_dsm30, elev_mean = zonal_center_stats(
                    clipped_ring, elevation, valid_elevation, transform30
                )

                records.append(
                    {
                        "source_id": int(source_id),
                        "ring_id": int(ring_id),
                        "n_ndvi10": int(n_ndvi10),
                        "delta_ndvi_mean": delta_mean,
                        "n_dsm30": int(n_dsm30),
                        "elevation_mean": elev_mean,
                        "geometry": clipped_ring,
                    }
                )

    columns = [
        "source_id",
        "ring_id",
        "n_ndvi10",
        "delta_ndvi_mean",
        "n_dsm30",
        "elevation_mean",
        "geometry",
    ]

    gdf = gpd.GeoDataFrame(records, columns=columns, geometry="geometry", crs=TARGET_CRS)

    gdf["source_id"] = gdf["source_id"].astype("int64")
    gdf["ring_id"] = gdf["ring_id"].astype("int64")
    gdf["n_ndvi10"] = gdf["n_ndvi10"].astype("int64")
    gdf["n_dsm30"] = gdf["n_dsm30"].astype("int64")
    gdf["delta_ndvi_mean"] = pd.to_numeric(
        gdf["delta_ndvi_mean"], errors="coerce"
    ).astype("float64")
    gdf["elevation_mean"] = pd.to_numeric(
        gdf["elevation_mean"], errors="coerce"
    ).astype("float64")

    gdf = gdf[columns]

    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    gdf.to_file(OUTPUT_PATH, layer="rings", driver="GPKG", index=False)


if __name__ == "__main__":
    main()