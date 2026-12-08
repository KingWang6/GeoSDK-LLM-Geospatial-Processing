import os
import numpy as np
import rasterio
import rasterio.features
from rasterio.crs import CRS
import geopandas as gpd
from shapely import box
from shapely.geometry import mapping

INPUT_PATHS = {
    "aoi_nj": "inputs/resource_000.gpkg",
    "dsm_nj": "inputs/resource_002.tif",
    "img_may": "inputs/resource_001.tif",
}
OUTPUT_PATH = "outputs/result.gpkg"
TARGET_CRS = "EPSG:32650"
GRID_ROWS = 2
GRID_COLS = 2


def read_band(src, band_idx):
    arr = src.read(band_idx).astype(np.float64)
    nodata = src.nodatavals[band_idx - 1] if src.nodatavals else None
    if nodata is not None and not np.isnan(nodata):
        arr[arr == nodata] = np.nan
    return arr


def compute_ndwi(b3, b8):
    valid_input = np.isfinite(b3) & np.isfinite(b8)
    denom = b3 + b8
    valid_denom = np.abs(denom) > 1e-6
    valid = valid_input & valid_denom
    ndwi = np.full_like(b3, np.nan, dtype=np.float64)
    ndwi[valid] = (b3[valid] - b8[valid]) / denom[valid]
    return ndwi


def compute_elevation(dsm):
    elev = dsm.astype(np.float64)
    return elev


def zonal_centers(geom, values, transform, shape):
    if geom is None or geom.is_empty:
        return 0, None
    mask = rasterio.features.geometry_mask(
        [mapping(geom)],
        transform=transform,
        out_shape=shape,
        all_touched=False,
        invert=True,
    )
    vals = values[mask]
    valid = np.isfinite(vals)
    count = int(valid.sum())
    if count == 0:
        return 0, None
    mean = float(np.mean(vals[valid]))
    return count, mean


def build_grid(aoi_union, rows, cols):
    minx, miny, maxx, maxy = aoi_union.bounds
    ys = np.linspace(maxy, miny, rows + 1)
    xs = np.linspace(minx, maxx, cols + 1)

    cells = []
    grid_ids = []
    grid_id = 1
    for r in range(rows):
        top = ys[r]
        bottom = ys[r + 1]
        for c in range(cols):
            left = xs[c]
            right = xs[c + 1]
            cell = box(left, bottom, right, top)
            clipped = cell.intersection(aoi_union)
            cells.append(clipped)
            grid_ids.append(grid_id)
            grid_id += 1

    gdf = gpd.GeoDataFrame(
        {"grid_id": grid_ids, "geometry": cells},
        crs=TARGET_CRS,
    )
    return gdf


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"]).to_crs(TARGET_CRS)
    aoi_union = aoi.geometry.union_all()

    grid_gdf = build_grid(aoi_union, GRID_ROWS, GRID_COLS)

    with rasterio.open(INPUT_PATHS["img_may"]) as src_img:
        b3 = read_band(src_img, 1)
        b8 = read_band(src_img, 3)
        ndwi = compute_ndwi(b3, b8)
        img_transform = src_img.transform
        img_shape = (src_img.height, src_img.width)

    with rasterio.open(INPUT_PATHS["dsm_nj"]) as src_dsm:
        dsm = read_band(src_dsm, 1)
        elev = compute_elevation(dsm)
        dsm_transform = src_dsm.transform
        dsm_shape = (src_dsm.height, src_dsm.width)

    n_ndwi10 = []
    ndwi_mean = []
    n_dsm30 = []
    elevation_mean = []

    for geom in grid_gdf.geometry:
        cnt_n, mean_n = zonal_centers(geom, ndwi, img_transform, img_shape)
        cnt_d, mean_d = zonal_centers(geom, elev, dsm_transform, dsm_shape)
        n_ndwi10.append(cnt_n)
        ndwi_mean.append(mean_n)
        n_dsm30.append(cnt_d)
        elevation_mean.append(mean_d)

    out_gdf = gpd.GeoDataFrame(
        {
            "grid_id": grid_gdf["grid_id"].astype(int),
            "n_ndwi10": np.array(n_ndwi10, dtype=np.int64),
            "ndwi_mean": np.array(ndwi_mean, dtype=np.float64),
            "n_dsm30": np.array(n_dsm30, dtype=np.int64),
            "elevation_mean": np.array(elevation_mean, dtype=np.float64),
            "geometry": grid_gdf.geometry,
        },
        crs=TARGET_CRS,
    )

    out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()