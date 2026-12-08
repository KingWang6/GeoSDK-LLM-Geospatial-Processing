import json
import os

import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view


WINDOW_SIZE = 11
HALF_WINDOW = WINDOW_SIZE // 2
NODATA = -9999.0
OUTPUT_DIR = "outputs"
MANIFEST_PATH = os.path.join(OUTPUT_DIR, "result.json")


def compute_dsm_metrics(input_path, output_path):
    with rasterio.open(input_path) as src:
        src_masked = src.read(1, masked=True).astype(np.float64)
        elevation = src_masked.filled(np.nan)
        valid = (~np.ma.getmaskarray(src_masked)) & np.isfinite(elevation)

        height = src.height
        width = src.width

        relief = np.full((height, width), NODATA, dtype=np.float64)
        local_deviation = np.full((height, width), NODATA, dtype=np.float64)

        if height >= WINDOW_SIZE and width >= WINDOW_SIZE:
            safe_elevation = np.where(valid, elevation, 0.0)

            windows = sliding_window_view(
                safe_elevation, (WINDOW_SIZE, WINDOW_SIZE)
            )
            valid_windows = sliding_window_view(
                valid, (WINDOW_SIZE, WINDOW_SIZE)
            )

            complete_window = valid_windows.all(axis=(-1, -2))
            window_max = windows.max(axis=(-1, -2))
            window_min = windows.min(axis=(-1, -2))
            window_mean = windows.mean(axis=(-1, -2))

            center_elevation = elevation[
                HALF_WINDOW:height - HALF_WINDOW,
                HALF_WINDOW:width - HALF_WINDOW,
            ]

            relief_values = window_max - window_min
            deviation_values = center_elevation - window_mean

            relief_inner = np.full_like(relief_values, NODATA, dtype=np.float64)
            deviation_inner = np.full_like(
                deviation_values, NODATA, dtype=np.float64
            )

            relief_inner[complete_window] = relief_values[complete_window]
            deviation_inner[complete_window] = deviation_values[complete_window]

            relief[
                HALF_WINDOW:height - HALF_WINDOW,
                HALF_WINDOW:width - HALF_WINDOW,
            ] = relief_inner
            local_deviation[
                HALF_WINDOW:height - HALF_WINDOW,
                HALF_WINDOW:width - HALF_WINDOW,
            ] = deviation_inner

        profile = src.profile.copy()
        profile.update(
            count=2,
            dtype="float64",
            nodata=NODATA,
            compress="deflate",
        )

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(relief, 1)
            dst.write(local_deviation, 2)
            dst.set_band_description(1, "relief_11")
            dst.set_band_description(2, "local_deviation_11")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    jobs = [
        (
            "jiangning",
            "inputs/resource_000.tif",
            os.path.join(OUTPUT_DIR, "jiangning_dsm_11x11.tif"),
        ),
        (
            "huangshan",
            "inputs/resource_001.tif",
            os.path.join(OUTPUT_DIR, "huangshan_dsm_11x11.tif"),
        ),
    ]

    manifest = {}
    for name, input_path, output_path in jobs:
        compute_dsm_metrics(input_path, output_path)
        manifest[name] = output_path.replace(os.sep, "/")

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()