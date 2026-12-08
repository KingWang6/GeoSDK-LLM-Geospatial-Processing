import os
import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask
from shapely.geometry import box, mapping

INPUT_PATHS = {
    "aoi_nj": "inputs/resource_000.gpkg",
    "img_may": "inputs/resource_001.tif",
    "img_nov": "inputs/resource_002.tif",
    "mask_pair": "inputs/resource_003.tif",
}

OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
GRID_ROWS = 2
GRID_COLS = 2


def read_named_band(src, name):
    """Read a raster band by its description name, falling back to expected order."""
    idx = None
    descriptions = src.descriptions or ()
    for i, desc in enumerate(descriptions, start=1):
        if desc == name:
            idx = i
            break
    if idx is None:
        fallback = {"B3": 1, "B4": 2, "B8": 3}
        idx = fallback[name]
    return src.read(idx)


def band_valid(arr, nodata):
    """Return boolean mask of finite, non-nodata pixels."""
    valid = np.isfinite(arr)
    if nodata is not None and not np.isnan(nodata):
        valid &= arr != nodata
    return valid


def compute_ndvi(b4, b8, nodata_b4, nodata_b8):
    """Compute NDVI with the task's validity rules."""
    valid = band_valid(b4, nodata_b4) & band_valid(b8, nodata_b8)
    denom = b8 + b4
    valid &= np.abs(denom) > 1e-6
    ndvi = np.empty_like(b4, dtype=np.float64)
    ndvi.fill(np.nan)
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi, valid


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load AOI and reproject to the raster CRS
    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"])
    aoi = aoi.to_crs(TARGET_CRS)
    minx, miny, maxx, maxy = aoi.total_bounds

    # Build 2x2 grid over the AOI bounding box, north-to-south, west-to-east
    dx = (maxx - minx) / GRID_COLS
    dy = (maxy - miny) / GRID_ROWS

    grid_polys = []
    grid_ids = []
    for row in range(GRID_ROWS):
        y_top = maxy - row * dy
        y_bottom = maxy - (row + 1) * dy
        for col in range(GRID_COLS):
            x_left = minx + col * dx
            x_right = minx + (col + 1) * dx
            grid_polys.append(box(x_left, y_bottom, x_right, y_top))
            grid_ids.append(row * GRID_COLS + col + 1)

    # Read rasters
    with rasterio.open(INPUT_PATHS["img_may"]) as src_may, \
         rasterio.open(INPUT_PATHS["img_nov"]) as src_nov, \
         rasterio.open(INPUT_PATHS["mask_pair"]) as src_mask:

        transform = src_may.transform
        height = src_may.height
        width = src_may.width

        b3_may = read_named_band(src_may, "B3")
        b4_may = read_named_band(src_may, "B4")
        b8_may = read_named_band(src_may, "B8")

        b3_nov = read_named_band(src_nov, "B3")
        b4_nov = read_named_band(src_nov, "B4")
        b8_nov = read_named_band(src_nov, "B8")

        mask_arr = src_mask.read(1)

        ndvi_may, valid_may = compute_ndvi(b4_may, b8_may, src_may.nodata, src_may.nodata)
        ndvi_nov, valid_nov = compute_ndvi(b4_nov, b8_nov, src_nov.nodata, src_nov.nodata)

        pair_valid = valid_may & valid_nov & (mask_arr == 1)

        diff = np.empty_like(ndvi_may, dtype=np.float64)
        diff.fill(np.nan)
        diff[pair_valid] = ndvi_nov[pair_valid] - ndvi_may[pair_valid]

        decrease = pair_valid & (diff <= -0.2)
        increase = pair_valid & (diff >= 0.2)
        stable = pair_valid & ~decrease & ~increase

        # Zonal counts using pixel centers
        records = []
        for grid_id, poly in zip(grid_ids, grid_polys):
            geom = mapping(poly)
            cell_mask = geometry_mask(
                [geom],
                out_shape=(height, width),
                transform=transform,
                all_touched=False,
                invert=True,
            )

            records.append({
                "grid_id": grid_id,
                "n_pair": int(np.count_nonzero(pair_valid & cell_mask)),
                "n_decrease": int(np.count_nonzero(decrease & cell_mask)),
                "n_stable": int(np.count_nonzero(stable & cell_mask)),
                "n_increase": int(np.count_nonzero(increase & cell_mask)),
                "geometry": poly,
            })

    gdf = gpd.GeoDataFrame(records, columns=[
        "grid_id", "n_pair", "n_decrease", "n_stable", "n_increase", "geometry"
    ], crs=TARGET_CRS)

    gdf.to_file(OUTPUT_PATH, layer="result", driver="GPKG", engine="pyogrio")


if __name__ == "__main__":
    main()