import os
import numpy as np
import rasterio

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"


def sliding_window(arr, window_size):
    """Return a strided sliding-window view of a 2-D array."""
    if window_size % 2 == 0:
        raise ValueError("window_size must be odd")
    r = window_size // 2
    h, w = arr.shape
    new_shape = (h - 2 * r, w - 2 * r, window_size, window_size)
    new_strides = arr.strides + arr.strides
    return np.lib.stride_tricks.as_strided(arr, shape=new_shape, strides=new_strides)


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with rasterio.open(INPUT_PATH) as src:
        band = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs
        width = src.width
        height = src.height
        profile = src.profile.copy()

        # Prepare a float array where invalid cells are NaN
        data = band.astype(np.float64)
        invalid = band.mask
        data[invalid] = np.nan

        window_size = 7
        radius = window_size // 2  # 3

        # Sliding-window view of the interior
        view = sliding_window(data, window_size)

        # Max and min over each window; windows containing NaN become NaN
        win_max = np.nanmax(view, axis=(2, 3))
        win_min = np.nanmin(view, axis=(2, 3))
        relief = win_max - win_min

        # Classify valid relief values
        classified = np.empty_like(relief, dtype=np.uint8)
        classified[:] = 0  # placeholder, will be masked
        classified = np.where(relief < 100, 1, classified)
        classified = np.where((relief >= 100) & (relief < 200), 2, classified)
        classified = np.where(relief >= 200, 3, classified)

        # Build full-size output, default invalid (nodata = 0)
        out_nodata = 0
        out = np.full((height, width), out_nodata, dtype=np.uint8)

        # Place interior results; any window with NaN is already NaN -> classified stays 0
        # because np.where with NaN conditions yields NaN, cast to 0? Actually NaN comparisons false,
        # so classified may remain 0 for invalid windows. Explicitly mask invalid windows.
        valid_windows = np.all(~np.isnan(view), axis=(2, 3))
        interior = np.full_like(classified, out_nodata, dtype=np.uint8)
        interior[valid_windows] = classified[valid_windows]

        out[radius : height - radius, radius : width - radius] = interior

        # Update profile for output
        profile.update(
            dtype=rasterio.uint8,
            count=1,
            nodata=out_nodata,
            compress="deflate",
            tiled=False,
        )

        with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
            dst.write(out, 1)
            dst.set_band_description(1, "relief_class_7")


if __name__ == "__main__":
    main()