import os
import numpy as np
import rasterio

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.tif"


def compute_horn_slope_classes(elevation, valid_mask, transform):
    """
    Compute 3x3 Horn slope in degrees, then classify:
      slope < 5       -> 1
      5 <= slope < 15 -> 2
      slope >= 15     -> 3
    Cells on the outer border or with any non-valid 3x3 neighbor remain 0 (nodata).
    """
    height, width = elevation.shape
    out = np.zeros((height, width), dtype=np.uint8)

    if height < 3 or width < 3:
        return out

    z = np.where(valid_mask, elevation.astype(np.float64), np.nan)

    # 3x3 neighborhood views for interior pixels
    z1 = z[0:height - 2, 0:width - 2]
    z2 = z[0:height - 2, 1:width - 1]
    z3 = z[0:height - 2, 2:width]
    z4 = z[1:height - 1, 0:width - 2]
    z5 = z[1:height - 1, 1:width - 1]
    z6 = z[1:height - 1, 2:width]
    z7 = z[2:height, 0:width - 2]
    z8 = z[2:height, 1:width - 1]
    z9 = z[2:height, 2:width]

    window_valid = (
        np.isfinite(z1) & np.isfinite(z2) & np.isfinite(z3) &
        np.isfinite(z4) & np.isfinite(z5) & np.isfinite(z6) &
        np.isfinite(z7) & np.isfinite(z8) & np.isfinite(z9)
    )

    xres = abs(transform.a)
    yres = abs(transform.e)

    if xres == 0.0 or yres == 0.0:
        return out

    # Horn 3x3 gradient
    dzdx = ((z3 + 2.0 * z6 + z9) - (z1 + 2.0 * z4 + z7)) / (8.0 * xres)
    dzdy = ((z7 + 2.0 * z8 + z9) - (z1 + 2.0 * z2 + z3)) / (8.0 * yres)

    slope_rad = np.arctan(np.sqrt(dzdx * dzdx + dzdy * dzdy))
    slope_deg = np.degrees(slope_rad)

    usable = window_valid & np.isfinite(slope_deg)

    interior = out[1:height - 1, 1:width - 1]
    interior[usable & (slope_deg < 5.0)] = 1
    interior[usable & (slope_deg >= 5.0) & (slope_deg < 15.0)] = 2
    interior[usable & (slope_deg >= 15.0)] = 3

    return out


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH) or ".", exist_ok=True)

    with rasterio.open(INPUT_PATH) as src:
        band = src.read(1, masked=True).astype("float64")
        elevation = band.filled(np.nan)
        mask = np.ma.getmaskarray(band)
        valid_mask = (~mask) & np.isfinite(elevation)

        if src.nodata is not None and np.isfinite(src.nodata):
            valid_mask &= ~np.isclose(elevation, src.nodata, equal_nan=False)

        slope_class = compute_horn_slope_classes(
            elevation=elevation,
            valid_mask=valid_mask,
            transform=src.transform,
        )

        profile = {
            "driver": "GTiff",
            "height": src.height,
            "width": src.width,
            "count": 1,
            "dtype": "uint8",
            "crs": src.crs,
            "transform": src.transform,
            "nodata": 0,
            "compress": "deflate",
        }

        with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
            dst.write(slope_class, 1)
            dst.set_band_description(1, "slope_class")


if __name__ == "__main__":
    main()