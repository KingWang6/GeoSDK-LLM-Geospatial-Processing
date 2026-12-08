import os
import numpy as np
import rasterio
from rasterio import features
import geopandas as gpd
from shapely.geometry import shape, Polygon

# Input / output paths
IMG_MAY_PATH = "inputs/resource_000.tif"
IMG_NOV_PATH = "inputs/resource_001.tif"
MASK_PAIR_PATH = "inputs/resource_002.tif"
OUTPUT_PATH = "outputs/result.gpkg"


def read_band_as_float(src, band_idx):
    """Read a raster band as float64, treating finite nodata values as NaN."""
    data = src.read(band_idx).astype(np.float64)
    nodata = src.nodatavals[band_idx - 1]
    if nodata is not None and np.isfinite(nodata):
        data[data == nodata] = np.nan
    return data


def compute_ndwi(b3, b8):
    """Compute NDWI = (B3 - B8) / (B3 + B8) with explicit invalid rules."""
    denom = b3 + b8
    invalid = (~np.isfinite(b3)) | (~np.isfinite(b8)) | (np.abs(denom) <= 1e-6)
    ndwi = np.full(b3.shape, np.nan, dtype=np.float64)
    valid = ~invalid
    ndwi[valid] = (b3[valid] - b8[valid]) / denom[valid]
    return ndwi


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    # Load rasters
    with rasterio.open(IMG_MAY_PATH) as src_may, \
         rasterio.open(IMG_NOV_PATH) as src_nov, \
         rasterio.open(MASK_PAIR_PATH) as src_mask:

        # Bands: B3=1, B4=2, B8=3; NDWI needs B3 and B8 only
        may_b3 = read_band_as_float(src_may, 1)
        may_b8 = read_band_as_float(src_may, 3)
        nov_b3 = read_band_as_float(src_nov, 1)
        nov_b8 = read_band_as_float(src_nov, 3)

        mask = src_mask.read(1)

        transform = src_may.transform
        crs = src_may.crs

    # NDWI for both dates
    ndwi_may = compute_ndwi(may_b3, may_b8)
    ndwi_nov = compute_ndwi(nov_b3, nov_b8)

    # Common support: mask_pair == 1 and both NDWI values finite
    common_valid = (mask == 1) & np.isfinite(ndwi_may) & np.isfinite(ndwi_nov)

    # Water candidates: NDWI > 0.1
    water_may = common_valid & (ndwi_may > 0.1)
    water_nov = common_valid & (ndwi_nov > 0.1)

    # Categories
    gain = water_nov & (~water_may)          # new water in November
    loss = water_may & (~water_nov)          # water lost by November
    persistent = water_may & water_nov       # water in both dates

    # Exact pixel counts
    counts = {
        "gain": int(np.count_nonzero(gain)),
        "loss": int(np.count_nonzero(loss)),
        "persistent": int(np.count_nonzero(persistent)),
    }

    pixel_area = abs(transform.a * transform.e)

    # Classification raster for polygonization
    class_raster = np.zeros(mask.shape, dtype=np.uint8)
    class_raster[gain] = 1
    class_raster[loss] = 2
    class_raster[persistent] = 3

    code_to_category = {1: "gain", 2: "loss", 3: "persistent"}

    # Polygonize non-background pixels
    geoms = []
    categories = []
    for geom_dict, val in features.shapes(class_raster, transform=transform):
        if val > 0:
            geoms.append(shape(geom_dict))
            categories.append(code_to_category[int(val)])

    if geoms:
        gdf = gpd.GeoDataFrame({"category": categories, "geometry": geoms}, crs=crs)
        dissolved = gdf.dissolve(by="category", as_index=False)
    else:
        dissolved = gpd.GeoDataFrame(
            {"category": [], "geometry": gpd.GeoSeries([], crs=crs)}
        )

    # Build final result with all three categories, preserving empty classes
    rows = []
    for cat in ["gain", "loss", "persistent"]:
        if cat in dissolved["category"].values:
            geom = dissolved.loc[dissolved["category"] == cat, "geometry"].iloc[0]
        else:
            geom = Polygon()
        rows.append({
            "category": cat,
            "pixel_count": counts[cat],
            "area_m2": counts[cat] * pixel_area,
            "geometry": geom,
        })

    result = gpd.GeoDataFrame(rows, crs=crs)
    result = result[["category", "pixel_count", "area_m2", "geometry"]]

    # Write single-layer GeoPackage
    result.to_file(OUTPUT_PATH, driver="GPKG", layer="water_change")


if __name__ == "__main__":
    main()