import os
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import rasterize

INPUT_PATHS = {
    "aoi_nj": "inputs/resource_001.gpkg",
    "bus_routes": "inputs/resource_000.gpkg",
    "img_may": "inputs/resource_002.tif",
    "img_nov": "inputs/resource_003.tif",
    "mask_pair": "inputs/resource_004.tif",
}

OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
BUFFER_DIST = 50.0
EPS = 1e-6
DECREASE_THRESHOLD = -0.2


def read_reflectance_bands(src):
    """Read B3, B4, B8 as float64 arrays with NaN for nodata/non-finite."""
    b3 = src.read(1, masked=True).filled(np.nan).astype(np.float64)
    b4 = src.read(2, masked=True).filled(np.nan).astype(np.float64)
    b8 = src.read(3, masked=True).filled(np.nan).astype(np.float64)
    return b3, b4, b8


def ndvi_valid(b3, b4, b8):
    """Return NDVI and validity mask according to the public rules."""
    denom = b8 + b4
    valid = (
        np.isfinite(b3)
        & np.isfinite(b4)
        & np.isfinite(b8)
        & (np.abs(denom) > EPS)
    )
    ndvi = np.where(valid, (b8 - b4) / denom, np.nan)
    return ndvi, valid


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load vectors and reproject to the working CRS (EPSG:32650)
    routes = gpd.read_file(INPUT_PATHS["bus_routes"])
    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"])

    routes = routes.to_crs(TARGET_CRS)
    aoi = aoi.to_crs(TARGET_CRS)
    aoi_union = aoi.unary_union

    # Clip routes to AOI and keep only non-zero line parts
    clipped = gpd.clip(routes, aoi)
    clipped = clipped[~clipped.is_empty].copy()
    clipped = clipped.explode(index_parts=False).reset_index(drop=True)
    clipped = clipped[clipped.geom_type.isin(["LineString", "MultiLineString"])].copy()
    clipped = clipped[clipped.length > 0].copy()

    if clipped.empty:
        out_gdf = gpd.GeoDataFrame(
            {
                "source_id": [],
                "n_pair": [],
                "n_decrease": [],
                "decrease_ratio": [],
            },
            geometry=gpd.GeoSeries([], crs=TARGET_CRS),
            crs=TARGET_CRS,
        )
        out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", index=False)
        return

    # Build the 50 m buffer zone per source_id, dissolved and clipped to AOI
    buffer_zones = {}
    for sid, group in clipped.groupby("source_id"):
        line_union = group.unary_union
        buf = line_union.buffer(BUFFER_DIST)
        buf_clip = buf.intersection(aoi_union)
        if not buf_clip.is_empty:
            buffer_zones[sid] = buf_clip

    # Read imagery and compute pair-valid NDVI decrease mask
    with rasterio.open(INPUT_PATHS["img_may"]) as src_may, \
         rasterio.open(INPUT_PATHS["img_nov"]) as src_nov, \
         rasterio.open(INPUT_PATHS["mask_pair"]) as src_mask:

        b3_may, b4_may, b8_may = read_reflectance_bands(src_may)
        b3_nov, b4_nov, b8_nov = read_reflectance_bands(src_nov)

        ndvi_may, valid_may = ndvi_valid(b3_may, b4_may, b8_may)
        ndvi_nov, valid_nov = ndvi_valid(b3_nov, b4_nov, b8_nov)

        mask_arr = src_mask.read(1, masked=True).filled(np.nan)
        mask_valid = np.isfinite(mask_arr) & (mask_arr == 1)

        pair_valid = valid_may & valid_nov & mask_valid
        delta = np.where(pair_valid, ndvi_nov - ndvi_may, np.nan)
        decrease = pair_valid & (delta <= DECREASE_THRESHOLD)

        shape = (src_may.height, src_may.width)
        transform = src_may.transform

    # Count pixels per source_id buffer zone using pixel-center coverage
    rows = []
    for sid, group in clipped.groupby("source_id"):
        line_geom = group.unary_union
        if line_geom.is_empty or line_geom.length == 0:
            continue

        zone = buffer_zones.get(sid, None)
        if zone is None or zone.is_empty:
            n_pair = 0
            n_decrease = 0
        else:
            zone_mask = rasterize(
                [(zone, 1)],
                out_shape=shape,
                transform=transform,
                fill=0,
                all_touched=False,
                dtype=np.uint8,
            )
            n_pair = int(np.count_nonzero(pair_valid & (zone_mask == 1)))
            n_decrease = int(np.count_nonzero(decrease & (zone_mask == 1)))

        decrease_ratio = n_decrease / n_pair if n_pair > 0 else None

        rows.append(
            {
                "source_id": int(sid),
                "n_pair": n_pair,
                "n_decrease": n_decrease,
                "decrease_ratio": decrease_ratio,
                "geometry": line_geom,
            }
        )

    out_gdf = gpd.GeoDataFrame(rows, crs=TARGET_CRS)
    out_gdf = out_gdf.sort_values("source_id").reset_index(drop=True)
    out_gdf = out_gdf[
        ["source_id", "n_pair", "n_decrease", "decrease_ratio", "geometry"]
    ]

    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", index=False)


if __name__ == "__main__":
    main()