import os
import numpy as np
import rasterio
from rasterio import features
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon, shape
from shapely.ops import unary_union
from shapely.wkt import loads as wkt_loads

IMG_MAY = "inputs/resource_000.tif"
IMG_NOV = "inputs/resource_001.tif"
MASK_PAIR = "inputs/resource_002.tif"
OUT_PATH = "outputs/result.gpkg"

BAND_FALLBACK = {"B3": 1, "B4": 2, "B8": 3}
EMPTY_MULTIPOLYGON = wkt_loads("MULTIPOLYGON EMPTY")


def band_index(src, name):
    descriptions = src.descriptions
    if descriptions:
        for i, desc in enumerate(descriptions, start=1):
            if desc == name:
                return i
    if name in BAND_FALLBACK and src.count >= BAND_FALLBACK[name]:
        return BAND_FALLBACK[name]
    raise ValueError(f"Band {name!r} not found in {src.name}")


def read_band(src, name):
    idx = band_index(src, name)
    return src.read(idx).astype(np.float64)


def compute_ndwi(b3, b8):
    denom = b3 + b8
    support = (
        np.isfinite(b3)
        & np.isfinite(b8)
        & np.isfinite(denom)
        & (np.abs(denom) > 1e-6)
    )
    result = np.full(b3.shape, np.nan, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        calc = (b3 - b8) / denom
    result[support] = calc[support]
    support &= np.isfinite(result)
    return result, support


def same_grid(src_a, src_b):
    if src_a.width != src_b.width or src_a.height != src_b.height:
        return False
    if src_a.crs != src_b.crs:
        return False
    return np.allclose(
        np.array(src_a.transform, dtype=np.float64),
        np.array(src_b.transform, dtype=np.float64),
        atol=1e-9,
        rtol=0.0,
    )


def extract_polygons(geom):
    if geom is None or geom.is_empty:
        return []
    geom_type = geom.geom_type
    if geom_type == "Polygon":
        return [geom]
    if geom_type == "MultiPolygon":
        return list(geom.geoms)
    if geom_type == "GeometryCollection":
        polygons = []
        for part in geom.geoms:
            polygons.extend(extract_polygons(part))
        return polygons
    return []


def to_multipolygon(geom):
    if geom is None or geom.is_empty:
        return EMPTY_MULTIPOLYGON
    if isinstance(geom, MultiPolygon):
        return geom
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    polygons = extract_polygons(geom)
    if not polygons:
        return EMPTY_MULTIPOLYGON
    return MultiPolygon(polygons)


def main():
    with (
        rasterio.open(IMG_MAY) as src_may,
        rasterio.open(IMG_NOV) as src_nov,
        rasterio.open(MASK_PAIR) as src_mask,
    ):
        if not same_grid(src_may, src_nov) or not same_grid(src_may, src_mask):
            raise ValueError("Input rasters must share the same grid, transform, and CRS.")

        b3_may = read_band(src_may, "B3")
        b8_may = read_band(src_may, "B8")
        b3_nov = read_band(src_nov, "B3")
        b8_nov = read_band(src_nov, "B8")

        mask_arr = src_mask.read(1)
        pair_valid = mask_arr == 1

        ndwi_may, ndwi_may_valid = compute_ndwi(b3_may, b8_may)
        ndwi_nov, ndwi_nov_valid = compute_ndwi(b3_nov, b8_nov)

        common = pair_valid & ndwi_may_valid & ndwi_nov_valid

        may_water = common & (ndwi_may > 0.1)
        nov_water = common & (ndwi_nov > 0.1)

        gain = common & (~may_water) & nov_water
        loss = common & may_water & (~nov_water)
        persistent = common & may_water & nov_water

        label = np.zeros(common.shape, dtype=np.int32)
        label[gain] = 1
        label[loss] = 2
        label[persistent] = 3

        transform = src_may.transform
        pixel_area = abs(transform.a * transform.e - transform.b * transform.d)

        geoms_by_code = {1: [], 2: [], 3: []}
        for geom_dict, value in features.shapes(
            label,
            mask=(label > 0).astype("uint8"),
            transform=transform,
            connectivity=4,
        ):
            code = int(value)
            if code in geoms_by_code:
                geoms_by_code[code].append(shape(geom_dict))

        category_codes = [
            ("gain", 1),
            ("loss", 2),
            ("persistent", 3),
        ]

        records = []
        for category, code in category_codes:
            pixel_count = int(np.count_nonzero(label == code))
            area_m2 = float(pixel_count * pixel_area)

            geoms = geoms_by_code[code]
            if geoms:
                geom = to_multipolygon(unary_union(geoms))
            else:
                geom = EMPTY_MULTIPOLYGON

            records.append(
                {
                    "category": category,
                    "pixel_count": pixel_count,
                    "area_m2": area_m2,
                    "geometry": geom,
                }
            )

        gdf = gpd.GeoDataFrame(
            records,
            columns=["category", "pixel_count", "area_m2", "geometry"],
            geometry="geometry",
            crs="EPSG:32650",
        )

        os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
        if os.path.exists(OUT_PATH):
            os.remove(OUT_PATH)

        gdf.to_file(
            OUT_PATH,
            layer="water_change",
            driver="GPKG",
            engine="pyogrio",
            index=False,
        )


if __name__ == "__main__":
    main()