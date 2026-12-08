import json
from pathlib import Path

import numpy as np
import rasterio


def read_band(path):
    with rasterio.open(path) as src:
        arr = src.read(1)
        mask = src.read_masks(1).astype(bool)
    valid = mask & np.isfinite(arr)
    return arr, valid


def elevation_stats(arr, valid):
    vals = arr[valid].astype(np.float64)
    n = int(vals.size)
    if n == 0:
        return n, None, None, None, None

    mean = float(np.mean(vals))
    p5, p50, p95 = np.percentile(vals, [5.0, 50.0, 95.0], method="linear")
    return n, mean, float(p5), float(p50), float(p95)


def horn_slope_values(arr, valid):
    height, width = arr.shape
    if height < 3 or width < 3:
        return np.empty(0, dtype=np.float64)

    safe = np.where(valid, arr, 0.0).astype(np.float64)

    z1 = safe[:-2, :-2]
    z2 = safe[:-2, 1:-1]
    z3 = safe[:-2, 2:]
    z4 = safe[1:-1, :-2]
    z5 = safe[1:-1, 1:-1]
    z6 = safe[1:-1, 2:]
    z7 = safe[2:, :-2]
    z8 = safe[2:, 1:-1]
    z9 = safe[2:, 2:]

    neighbor_valid = (
        valid[:-2, :-2] & valid[:-2, 1:-1] & valid[:-2, 2:]
        & valid[1:-1, :-2] & valid[1:-1, 1:-1] & valid[1:-1, 2:]
        & valid[2:, :-2] & valid[2:, 1:-1] & valid[2:, 2:]
    )

    gx = (z3 + 2.0 * z6 + z9 - z1 - 2.0 * z4 - z7) / 240.0
    gy = (z1 + 2.0 * z2 + z3 - z7 - 2.0 * z8 - z9) / 240.0

    slope = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))
    out = slope[neighbor_valid]
    out = out[np.isfinite(out)]
    return out.astype(np.float64)


def slope_stats(arr, valid):
    vals = horn_slope_values(arr, valid)
    n = int(vals.size)
    if n == 0:
        return n, None, None, None, None, None

    mean = float(np.mean(vals))

    c1 = int(np.count_nonzero((vals >= 0.0) & (vals < 5.0)))
    c2 = int(np.count_nonzero((vals >= 5.0) & (vals < 15.0)))
    c3 = int(np.count_nonzero((vals >= 15.0) & (vals < 30.0)))
    c4 = int(np.count_nonzero((vals >= 30.0) & (vals <= 90.0)))

    return n, mean, c1 / n, c2 / n, c3 / n, c4 / n


def main():
    inputs = [
        ("jiangning", Path("inputs/resource_000.tif")),
        ("huangshan", Path("inputs/resource_001.tif")),
    ]

    rows = []

    for region, path in inputs:
        arr, valid = read_band(path)

        n_elevation, elev_mean, elev_p5, elev_p50, elev_p95 = elevation_stats(arr, valid)
        n_slope, slope_mean, r1, r2, r3, r4 = slope_stats(arr, valid)

        rows.append(
            {
                "region": region,
                "n_elevation": n_elevation,
                "elev_mean": elev_mean,
                "elev_p5": elev_p5,
                "elev_p50": elev_p50,
                "elev_p95": elev_p95,
                "n_slope": n_slope,
                "slope_mean": slope_mean,
                "slope_ratio_1": r1,
                "slope_ratio_2": r2,
                "slope_ratio_3": r3,
                "slope_ratio_4": r4,
            }
        )

    output_path = Path("outputs/result.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()