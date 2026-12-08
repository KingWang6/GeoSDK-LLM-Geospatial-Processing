#!/usr/bin/env python3
import os
from pathlib import Path

import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask
from shapely import make_valid, unary_union
from shapely.geometry import GeometryCollection, mapping

INPUT_PATHS = {
    "aoi_nj": "inputs/resource_001.gpkg",
    "dsm_nj": "inputs/resource_005.tif",
    "img_may": "inputs/resource_002.tif",
    "img_nov": "inputs/resource_003.tif",
    "mask_pair": "inputs/resource_004.tif",
    "metro": "inputs/resource_000.gpkg",
}

OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"


def band_index(src, name):
    """Return 1-based band index by description, falling back to B3/B4/B8 order."""
    desc = src.descriptions
    if desc and name in desc:
        return desc.index(name) + 1
    order = ["B3", "B4", "B8"]
    if name in order:
        return order.index(name) + 1
    raise ValueError(f"Band {name} not found in {src.name}")


def ndvi_and_valid(path):
    """Compute NDVI and a validity mask for one image."""
    with rasterio.open(path) as src:
        b4 = src.read(band_index(src, "B4"), masked=True)
        b8 = src.read(band_index(src, "B8"), masked=True)

    denom = b4.data + b8.data
    valid = (~b4.mask) & (~b8.mask) & (np.abs(denom) > 1e-6)

    ndvi = np.full(b4.shape, np.nan, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi[valid] = (b8.data[valid] - b4.data[valid]) / denom[valid]
    return ndvi, valid


def polygonal_part(geom):
    """Keep only polygonal parts of a geometry, making it valid first."""
    if geom is None or geom.is_empty:
        return GeometryCollection()
    geom = make_valid(geom)
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    parts = []
    for g in getattr(geom, "geoms", []):
        if g.geom_type in ("Polygon", "MultiPolygon"):
            parts.append(g)
        elif hasattr(g, "geoms"):
            for gg in g.geoms:
                if gg.geom_type in ("Polygon", "MultiPolygon"):
                    parts.append(gg)
    if not parts:
        return GeometryCollection()
    return unary_union(parts)


def build_rings(point, aoi):
    """Build 0–250 m and 250–750 m rings clipped to the AOI."""
    inner_buf = point.buffer(250)
    outer_buf = point.buffer(750)

    ring_0_250 = polygonal_part(inner_buf.intersection(aoi))
    ring_250_750 = polygonal_part(outer_buf.difference(inner_buf).intersection(aoi))
    return ring_0_250, ring_250_750


def zonal_mean_count(geom, values, transform, shape):
    """Mean and count using pixel centers only (all_touched=False)."""
    if geom is None or geom.is_empty:
        return 0, None

    zone = geometry_mask(
        [(mapping(geom), 1)],
        out_shape=shape,
        transform=transform,
        invert=True,
        all_touched=False,
    )

    valid = ~np.isnan(values)
    in_zone = zone & valid
    count = int(np.count_nonzero(in_zone))
    if count == 0:
        return 0, None
    mean = float(np.mean(values[in_zone]))
    return count, mean


def main():
    # Load and reproject AOI and metro stations
    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"], engine="pyogrio").to_crs(TARGET_CRS)
    aoi_union = aoi.unary_union

    metro = gpd.read_file(INPUT_PATHS["metro"], engine="pyogrio")
    metro["source_id"] = metro.index.astype(int)
    metro = metro.to_crs(TARGET_CRS)

    stations = metro[metro.geometry.within(aoi_union)].copy().sort_values("source_id")

    # Compute paired NDVI difference on the 10 m support
    ndvi_may, valid_may = ndvi_and_valid(INPUT_PATHS["img_may"])
    ndvi_nov, valid_nov = ndvi_and_valid(INPUT_PATHS["img_nov"])

    with rasterio.open(INPUT_PATHS["mask_pair"]) as src:
        mask_arr = src.read(1, masked=True)
    mask_valid = (~mask_arr.mask) & (mask_arr.data == 1)

    pair_valid = valid_may & valid_nov & mask_valid
    delta_ndvi = np.full(ndvi_may.shape, np.nan, dtype=np.float64)
    delta_ndvi[pair_valid] = ndvi_nov[pair_valid] - ndvi_may[pair_valid]

    with rasterio.open(INPUT_PATHS["img_may"]) as src:
        ndvi_transform = src.transform
        ndvi_shape = src.shape

    # Load DSM on its original 30 m support
    with rasterio.open(INPUT_PATHS["dsm_nj"]) as src:
        elev = src.read(1, masked=True)
        elevation = np.full(elev.shape, np.nan, dtype=np.float64)
        elevation[~elev.mask] = elev.data[~elev.mask]
        dsm_transform = src.transform
        dsm_shape = src.shape

    # Build rings and compute zonal statistics
    rows = []
    for _, row in stations.iterrows():
        sid = int(row["source_id"])
        point = row.geometry
        ring_inner, ring_outer = build_rings(point, aoi_union)

        for ring_id, geom in ((1, ring_inner), (2, ring_outer)):
            n_ndvi10, delta_mean = zonal_mean_count(
                geom, delta_ndvi, ndvi_transform, ndvi_shape
            )
            n_dsm30, elev_mean = zonal_mean_count(
                geom, elevation, dsm_transform, dsm_shape
            )

            rows.append(
                {
                    "source_id": sid,
                    "ring_id": ring_id,
                    "n_ndvi10": n_ndvi10,
                    "delta_ndvi_mean": delta_mean,
                    "n_dsm30": n_dsm30,
                    "elevation_mean": elev_mean,
                    "geometry": geom,
                }
            )

    result = gpd.GeoDataFrame(rows, crs=TARGET_CRS)
    result = result[
        [
            "source_id",
            "ring_id",
            "n_ndvi10",
            "delta_ndvi_mean",
            "n_dsm30",
            "elevation_mean",
            "geometry",
        ]
    ]

    os.makedirs(Path(OUTPUT_PATH).parent, exist_ok=True)
    result.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()