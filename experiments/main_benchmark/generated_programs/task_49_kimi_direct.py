import os
import numpy as np
import rasterio
from rasterio.crs import CRS

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"


def horn_slope_deg(dem, xres, yres, nodata=None):
    h, w = dem.shape
    xres = abs(float(xres))
    yres = abs(float(yres))

    dem_f = dem.astype(np.float64, copy=True)
    if nodata is not None:
        dem_f[dem_f == nodata] = np.nan

    pad = np.full((h + 2, w + 2), np.nan, dtype=np.float64)
    pad[1:-1, 1:-1] = dem_f

    z1 = pad[0:h, 0:w]
    z2 = pad[0:h, 1:w + 1]
    z3 = pad[0:h, 2:w + 2]
    z4 = pad[1:h + 1, 0:w]
    z5 = pad[1:h + 1, 1:w + 1]
    z6 = pad[1:h + 1, 2:w + 2]
    z7 = pad[2:h + 2, 0:w]
    z8 = pad[2:h + 2, 1:w + 1]
    z9 = pad[2:h + 2, 2:w + 2]

    valid = (
        np.isfinite(z1) & np.isfinite(z2) & np.isfinite(z3) &
        np.isfinite(z4) & np.isfinite(z5) & np.isfinite(z6) &
        np.isfinite(z7) & np.isfinite(z8) & np.isfinite(z9)
    )

    dzdx = ((z3 + 2.0 * z6 + z9) - (z1 + 2.0 * z4 + z7)) / (8.0 * xres)
    dzdy = ((z7 + 2.0 * z8 + z9) - (z1 + 2.0 * z2 + z3)) / (8.0 * yres)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))

    slope = np.where(valid, slope, np.nan)
    return slope


def classify_slope(slope):
    out = np.zeros(slope.shape, dtype=np.uint8)
    out[slope < 5.0] = 1
    out[(slope >= 5.0) & (slope < 15.0)] = 2
    out[slope >= 15.0] = 3
    return out


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with rasterio.open(INPUT_PATH) as src:
        dem = src.read(1)
        transform = src.transform
        crs = src.crs
        nodata = src.nodata

    xres = transform[0]
    yres = transform[4]

    slope = horn_slope_deg(dem, xres, yres, nodata=nodata)
    slope_class = classify_slope(slope)

    profile = {
        "driver": "GTiff",
        "dtype": "uint8",
        "nodata": 0,
        "width": slope_class.shape[1],
        "height": slope_class.shape[0],
        "count": 1,
        "crs": CRS.from_epsg(32649),
        "transform": transform,
        "compress": "lzw",
        "tiled": False,
    }

    with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
        dst.write(slope_class, 1)
        dst.set_band_description(1, "slope_class")


if __name__ == "__main__":
    main()