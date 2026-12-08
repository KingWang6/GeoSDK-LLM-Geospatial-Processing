import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view
import json
import os
import warnings


def compute_focal_stats(data, size=11):
    """Compute focal min, max, mean over a complete odd-size square window.
    Any window containing a NaN (invalid) pixel yields NaN for all stats."""
    half = size // 2
    rows, cols = data.shape

    # Pad with NaN so border positions naturally become invalid
    padded = np.full((rows + 2 * half, cols + 2 * half), np.nan, dtype=np.float64)
    padded[half:half + rows, half:half + cols] = data

    # Sliding window view: shape (rows, cols, size, size)
    windows = sliding_window_view(padded, (size, size))

    # Detect windows that contain any NaN
    has_nan = np.isnan(windows).any(axis=(2, 3))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result_min = np.nanmin(windows, axis=(2, 3))
        result_max = np.nanmax(windows, axis=(2, 3))
        result_mean = np.nanmean(windows, axis=(2, 3))

    # Force NaN where any pixel in the window was invalid
    result_min[has_nan] = np.nan
    result_max[has_nan] = np.nan
    result_mean[has_nan] = np.nan

    return result_min, result_max, result_mean


def process_dsm(input_path, output_path):
    """Load a single-band DSM, compute relief_11 and local_deviation_11, write 2-band GeoTIFF."""
    with rasterio.open(input_path) as src:
        data = src.read(1).astype(np.float64)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs
        width = src.width
        height = src.height

        # Convert nodata sentinel to NaN for uniform handling
        if nodata is not None:
            data[data == nodata] = np.nan

    # Focal statistics with 11x11 window (half-window = 5)
    fmin, fmax, fmean = compute_focal_stats(data, size=11)

    # relief_11 = window max - window min
    relief = fmax - fmin

    # local_deviation_11 = center elevation - window mean
    local_dev = data - fmean

    # Write output GeoTIFF
    with rasterio.open(
        output_path,
        'w',
        driver='GTiff',
        height=height,
        width=width,
        count=2,
        dtype='float64',
        crs=crs,
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(relief, 1)
        dst.write(local_dev, 2)
        dst.set_band_description(1, 'relief_11')
        dst.set_band_description(2, 'local_deviation_11')


def main():
    os.makedirs('outputs', exist_ok=True)

    # dsm_nj (Jiangning) -> inputs/resource_000.tif
    process_dsm('inputs/resource_000.tif', 'outputs/jiangning.tif')

    # dsm_hs (Huangshan) -> inputs/resource_001.tif
    process_dsm('inputs/resource_001.tif', 'outputs/huangshan.tif')

    # Write named-results manifest
    manifest = {
        "jiangning": "jiangning.tif",
        "huangshan": "huangshan.tif",
    }

    with open('outputs/result.json', 'w') as f:
        json.dump(manifest, f, indent=2)


if __name__ == '__main__':
    main()