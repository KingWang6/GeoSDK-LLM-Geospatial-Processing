import os

import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"

WINDOW_SIZE = 7
HALF_WINDOW = WINDOW_SIZE // 2

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

with rasterio.open(INPUT_PATH) as src:
    elevation = src.read(1, masked=True)
    profile = src.profile.copy()

    values = np.asarray(elevation.data, dtype=np.float64)
    mask = np.ma.getmaskarray(elevation)
    valid = (~mask) & np.isfinite(values)

    height, width = values.shape
    result = np.zeros((height, width), dtype=np.uint8)

    if height >= WINDOW_SIZE and width >= WINDOW_SIZE:
        value_windows = sliding_window_view(
            values, (WINDOW_SIZE, WINDOW_SIZE)
        )
        valid_windows = sliding_window_view(
            valid, (WINDOW_SIZE, WINDOW_SIZE)
        )

        complete_window = valid_windows.all(axis=(-2, -1))

        window_max = value_windows.max(axis=(-2, -1))
        window_min = value_windows.min(axis=(-2, -1))
        relief = window_max - window_min

        classes = np.zeros_like(relief, dtype=np.uint8)
        classes[complete_window & (relief < 100.0)] = 1
        classes[
            complete_window & (relief >= 100.0) & (relief < 200.0)
        ] = 2
        classes[complete_window & (relief >= 200.0)] = 3

        result[
            HALF_WINDOW:height - HALF_WINDOW,
            HALF_WINDOW:width - HALF_WINDOW,
        ] = classes

    profile.update(
        driver="GTiff",
        count=1,
        dtype="uint8",
        nodata=0,
        compress="lzw",
    )

    with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
        dst.write(result, 1)
        dst.set_band_description(1, "relief_class_7")