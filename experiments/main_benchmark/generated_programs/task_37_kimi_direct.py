import os
import json
import numpy as np
import rasterio

INPUTS = {
    "dsm_nj": "inputs/resource_000.tif",
    "dsm_hs": "inputs/resource_001.tif",
}

OUTPUT_DIR = "outputs"
MANIFEST_PATH = os.path.join(OUTPUT_DIR, "result.json")

WINDOW_SIZE = 11
RADIUS = WINDOW_SIZE // 2


def compute_metrics(input_path, output_path):
    with rasterio.open(input_path) as src:
        band_data = src.read(1, masked=True)
        profile = src.profile.copy()

    # Work in float64; treat input NoData/mask as NaN
    arr = band_data.astype(np.float64, copy=True)
    if np.ma.is_masked(band_data):
        arr[band_data.mask] = np.nan
    elif src.nodata is not None:
        arr[arr == src.nodata] = np.nan

    height, width = arr.shape

    relief = np.full((height, width), np.nan, dtype=np.float64)
    local_deviation = np.full((height, width), np.nan, dtype=np.float64)

    if height >= WINDOW_SIZE and width >= WINDOW_SIZE:
        windows = np.lib.stride_tricks.sliding_window_view(
            arr, (WINDOW_SIZE, WINDOW_SIZE)
        )  # shape: (H-10, W-10, 11, 11)

        win_max = np.nanmax(windows, axis=(2, 3))
        win_min = np.nanmin(windows, axis=(2, 3))
        win_mean = np.nanmean(windows, axis=(2, 3))

        # A window is valid only if every one of its 121 cells is finite
        valid = np.all(np.isfinite(windows), axis=(2, 3))

        row_slice = slice(RADIUS, height - RADIUS)
        col_slice = slice(RADIUS, width - RADIUS)

        relief[row_slice, col_slice][valid] = (win_max - win_min)[valid]
        centers = arr[row_slice, col_slice]
        local_deviation[row_slice, col_slice][valid] = (centers - win_mean)[valid]

    profile.update(
        count=2,
        dtype="float64",
        nodata=np.nan,
        compress="lzw",
    )

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(relief, 1)
        dst.write(local_deviation, 2)
        dst.set_band_description(1, "relief_11")
        dst.set_band_description(2, "local_deviation_11")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    results = {}

    # Jiangning
    jiangning_path = os.path.join(OUTPUT_DIR, "jiangning.tif")
    compute_metrics(INPUTS["dsm_nj"], jiangning_path)
    results["jiangning"] = jiangning_path

    # Huangshan
    huangshan_path = os.path.join(OUTPUT_DIR, "huangshan.tif")
    compute_metrics(INPUTS["dsm_hs"], huangshan_path)
    results["huangshan"] = huangshan_path

    manifest = {
        "type": "NamedResults",
        "results": results,
    }

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()