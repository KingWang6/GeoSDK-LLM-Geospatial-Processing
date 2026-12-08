import os
import numpy as np
import rasterio

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"
WINDOW_SIZE = 5
NODATA_OUT = -9999


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with rasterio.open(INPUT_PATH) as src:
        profile = src.profile.copy()
        crs = src.crs
        transform = src.transform
        width = src.width
        height = src.height

        # Read as masked array; nodata/invalid cells are masked
        band = src.read(1, masked=True)
        data = band.data
        mask = band.mask  # True where invalid

    # Output array initialized to NoData
    out = np.full((height, width), NODATA_OUT, dtype=np.int16)

    # A complete 5x5 window requires all cells valid and is only defined on the interior
    pad = WINDOW_SIZE // 2  # 2
    if height >= WINDOW_SIZE and width >= WINDOW_SIZE:
        # Sliding windows of shape (5, 5)
        data_windows = np.lib.stride_tricks.sliding_window_view(data, (WINDOW_SIZE, WINDOW_SIZE))
        mask_windows = np.lib.stride_tricks.sliding_window_view(mask, (WINDOW_SIZE, WINDOW_SIZE))

        # A window is valid only if no cell is masked
        valid_window = ~np.any(mask_windows, axis=(2, 3))

        # Max and min over each window
        win_max = np.max(data_windows, axis=(2, 3))
        win_min = np.min(data_windows, axis=(2, 3))

        relief = win_max - win_min

        # Classify: <50 -> 1, [50, 150) -> 2, >=150 -> 3
        classes = np.where(
            relief < 50,
            1,
            np.where(relief < 150, 2, 3)
        )

        # Assign only where the full window is valid
        interior = out[pad:height - pad, pad:width - pad]
        interior[valid_window] = classes[valid_window]

    # Update profile for output
    profile.update(
        driver="GTiff",
        count=1,
        dtype=out.dtype,
        nodata=NODATA_OUT,
        crs=crs,
        transform=transform,
        width=width,
        height=height,
        compress="lzw",
    )

    with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
        dst.write(out, 1)
        dst.set_band_description(1, "relief_class")


if __name__ == "__main__":
    main()