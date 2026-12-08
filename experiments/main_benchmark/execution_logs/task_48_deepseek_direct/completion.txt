import os
import numpy as np
import rasterio
from numpy.lib.stride_tricks import sliding_window_view

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

with rasterio.open(INPUT_PATH) as src:
    arr = src.read(1, masked=True)
    data = np.asarray(arr.data, dtype=np.float64)
    valid = ~(np.ma.getmaskarray(arr) | ~np.isfinite(data))

    height, width = data.shape
    relief = np.full((height, width), np.nan, dtype=np.float64)

    window_size = 5
    half = window_size // 2

    if height >= window_size and width >= window_size:
        data_windows = sliding_window_view(data, (window_size, window_size))
        valid_windows = sliding_window_view(valid, (window_size, window_size))

        complete_windows = valid_windows.all(axis=(-2, -1))
        win_max = np.max(data_windows, axis=(-2, -1))
        win_min = np.min(data_windows, axis=(-2, -1))
        win_relief = win_max - win_min

        relief[half:half + complete_windows.shape[0],
               half:half + complete_windows.shape[1]] = np.where(
            complete_windows, win_relief, np.nan
        )

    classified = np.zeros((height, width), dtype=np.uint8)

    valid_relief = np.isfinite(relief)
    classified[valid_relief & (relief < 50.0)] = 1
    classified[valid_relief & (relief >= 50.0) & (relief < 150.0)] = 2
    classified[valid_relief & (relief >= 150.0)] = 3

    profile = src.profile.copy()
    profile.update(
        count=1,
        dtype="uint8",
        nodata=0,
        compress="deflate"
    )

    with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
        dst.write(classified, 1)
        dst.set_band_description(1, "relief_class")