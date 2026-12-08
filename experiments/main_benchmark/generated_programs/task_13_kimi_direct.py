import os
import collections
import numpy as np
import rasterio
import rasterio.features
from shapely.geometry import shape
import geopandas as gpd

INPUT_PATHS = {
    "img_may": "inputs/resource_000.tif",
    "img_nov": "inputs/resource_001.tif",
    "mask_pair": "inputs/resource_002.tif",
}
OUTPUT_PATH = "outputs/result.gpkg"


def to_float_array(data):
    """Convert a possibly masked raster band to a float ndarray with NaN for invalid."""
    if isinstance(data, np.ma.MaskedArray):
        return data.filled(np.nan).astype(np.float64, copy=False)
    return np.asarray(data, dtype=np.float64)


def read_image_bands(path):
    """Read a 3-band image and return band arrays keyed by name."""
    with rasterio.open(path) as src:
        names = []
        for i in range(src.count):
            desc = src.descriptions[i]
            names.append(desc if desc else None)
        # Fallback to the known B3/B4/B8 order if descriptions are missing
        if None in names and src.count == 3:
            names = ["B3", "B4", "B8"]
        bands = {names[i]: src.read(i + 1, masked=True) for i in range(src.count)}
        return bands, src.transform, src.crs, src.height, src.width


def compute_ndvi(b8, b4):
    """NDVI = (B8 - B4) / (B8 + B4); invalid where input invalid or |denom| <= 1e-6."""
    b8 = to_float_array(b8)
    b4 = to_float_array(b4)
    with np.errstate(invalid="ignore", divide="ignore"):
        denom = b8 + b4
        ndvi = (b8 - b4) / denom
        valid = (
            np.isfinite(b8)
            & np.isfinite(b4)
            & np.isfinite(denom)
            & (np.abs(denom) > 1e-6)
        )
        ndvi = np.where(valid, ndvi, np.nan)
    return ndvi


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    may_bands, transform, crs, height, width = read_image_bands(INPUT_PATHS["img_may"])
    nov_bands, _, _, _, _ = read_image_bands(INPUT_PATHS["img_nov"])

    with rasterio.open(INPUT_PATHS["mask_pair"]) as src:
        mask_arr = src.read(1)
    mask_valid = mask_arr == 1

    ndvi_may = compute_ndvi(may_bands["B8"], may_bands["B4"])
    ndvi_nov = compute_ndvi(nov_bands["B8"], nov_bands["B4"])

    valid_may = np.isfinite(ndvi_may)
    valid_nov = np.isfinite(ndvi_nov)

    target = (
        valid_may
        & valid_nov
        & (ndvi_may >= 0.4)
        & (ndvi_nov >= 0.4)
        & mask_valid
    )

    with np.errstate(invalid="ignore"):
        delta = np.where(target, ndvi_nov - ndvi_may, np.nan)

    # 4-connected component labeling with minimum size of 20 pixels
    target_bool = target.astype(bool)
    visited = np.zeros_like(target_bool, dtype=bool)
    components = []
    for r in range(height):
        for c in range(width):
            if not target_bool[r, c] or visited[r, c]:
                continue

            queue = collections.deque([(r, c)])
            visited[r, c] = True
            pixels = []

            while queue:
                cr, cc = queue.popleft()
                pixels.append((cr, cc))

                nr = cr - 1
                if nr >= 0 and target_bool[nr, cc] and not visited[nr, cc]:
                    visited[nr, cc] = True
                    queue.append((nr, cc))

                nr = cr + 1
                if nr < height and target_bool[nr, cc] and not visited[nr, cc]:
                    visited[nr, cc] = True
                    queue.append((nr, cc))

                nc = cc - 1
                if nc >= 0 and target_bool[cr, nc] and not visited[cr, nc]:
                    visited[cr, nc] = True
                    queue.append((cr, nc))

                nc = cc + 1
                if nc < width and target_bool[cr, nc] and not visited[cr, nc]:
                    visited[cr, nc] = True
                    queue.append((cr, nc))

            if len(pixels) >= 20:
                components.append(pixels)

    # Sort by the northernmost then westernmost pixel of each component
    components.sort(key=lambda pixs: (min(p[0] for p in pixs), min(p[1] for p in pixs)))

    labels = np.zeros((height, width), dtype=np.int32)
    stats = {}

    for patch_id, pixels in enumerate(components, start=1):
        rows = [p[0] for p in pixels]
        cols = [p[1] for p in pixels]
        labels[rows, cols] = patch_id

        vals = delta[rows, cols]
        if np.any(np.isfinite(vals)):
            mean_delta = float(np.nanmean(vals))
        else:
            mean_delta = None

        stats[patch_id] = {
            "pixel_count": len(pixels),
            "area_m2": len(pixels) * 100.0,
            "mean_delta_ndvi": mean_delta,
        }

    records = []
    if stats:
        for geom_json, val in rasterio.features.shapes(
            labels, mask=labels > 0, transform=transform, connectivity=4
        ):
            patch_id = int(val)
            s = stats[patch_id]
            records.append(
                {
                    "patch_id": patch_id,
                    "pixel_count": s["pixel_count"],
                    "area_m2": s["area_m2"],
                    "mean_delta_ndvi": s["mean_delta_ndvi"],
                    "geometry": shape(geom_json),
                }
            )

    gdf = gpd.GeoDataFrame(
        records,
        columns=["patch_id", "pixel_count", "area_m2", "mean_delta_ndvi", "geometry"],
        crs=crs,
    )

    gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()