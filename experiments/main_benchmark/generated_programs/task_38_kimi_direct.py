import json
import os
import numpy as np
import rasterio

INPUTS = {
    "jiangning": "inputs/resource_000.tif",
    "huangshan": "inputs/resource_001.tif",
}
OUTPUT = "outputs/result.json"


def horn_slope(elev):
    """
    Compute slope (degrees) from a 2-D elevation array using the 3x3 Horn
    formula on a 30 m grid.  Any missing neighbour or outer border is invalid.
    """
    h, w = elev.shape
    if h < 3 or w < 3:
        return np.full_like(elev, np.nan)

    if isinstance(elev, np.ma.MaskedArray):
        data = elev.data
        mask = np.ma.getmaskarray(elev)
    else:
        data = elev
        mask = np.zeros_like(elev, dtype=bool)

    # z1..z9: north-to-south, west-to-east
    z1 = data[0:h - 2, 0:w - 2]
    z2 = data[0:h - 2, 1:w - 1]
    z3 = data[0:h - 2, 2:w]
    z4 = data[1:h - 1, 0:w - 2]
    z6 = data[1:h - 1, 2:w]
    z7 = data[2:h, 0:w - 2]
    z8 = data[2:h, 1:w - 1]
    z9 = data[2:h, 2:w]

    invalid = (
        mask[0:h - 2, 0:w - 2] |
        mask[0:h - 2, 1:w - 1] |
        mask[0:h - 2, 2:w] |
        mask[1:h - 1, 0:w - 2] |
        mask[1:h - 1, 2:w] |
        mask[2:h, 0:w - 2] |
        mask[2:h, 1:w - 1] |
        mask[2:h, 2:w]
    )

    gx = (z3 + 2.0 * z6 + z9 - z1 - 2.0 * z4 - z7) / 240.0
    gy = (z1 + 2.0 * z2 + z3 - z7 - 2.0 * z8 - z9) / 240.0

    slope_inner = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))
    slope_inner[invalid] = np.nan

    slope = np.full_like(data, np.nan, dtype=np.float64)
    slope[1:h - 1, 1:w - 1] = slope_inner
    return slope


def raster_stats(values):
    """Return count, mean, p5, p50, p95 for a 1-D valid values array."""
    if values.size == 0:
        return 0, None, None, None, None
    count = int(values.size)
    mean = float(np.mean(values))
    p5, p50, p95 = [float(x) for x in np.percentile(values, [5, 50, 95], method="linear")]
    return count, mean, p5, p50, p95


def slope_bins(values):
    """Return count, mean and four bin ratios for slope values."""
    if values.size == 0:
        return 0, None, None, None, None, None
    count = int(values.size)
    mean = float(np.mean(values))
    r1 = float(np.sum((values >= 0) & (values < 5)) / count)
    r2 = float(np.sum((values >= 5) & (values < 15)) / count)
    r3 = float(np.sum((values >= 15) & (values < 30)) / count)
    r4 = float(np.sum((values >= 30) & (values <= 90)) / count)
    return count, mean, r1, r2, r3, r4


def main():
    rows = []
    for region, path in INPUTS.items():
        with rasterio.open(path) as src:
            elev = src.read(1, masked=True)

        elev_valid = elev.compressed() if isinstance(elev, np.ma.MaskedArray) else elev.ravel()
        n_elev, elev_mean, elev_p5, elev_p50, elev_p95 = raster_stats(elev_valid)

        slope = horn_slope(elev)
        slope_valid = slope[~np.isnan(slope)]
        n_slope, slope_mean, sr1, sr2, sr3, sr4 = slope_bins(slope_valid)

        rows.append({
            "region": region,
            "n_elevation": n_elev,
            "elev_mean": elev_mean,
            "elev_p5": elev_p5,
            "elev_p50": elev_p50,
            "elev_p95": elev_p95,
            "n_slope": n_slope,
            "slope_mean": slope_mean,
            "slope_ratio_1": sr1,
            "slope_ratio_2": sr2,
            "slope_ratio_3": sr3,
            "slope_ratio_4": sr4,
        })

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()