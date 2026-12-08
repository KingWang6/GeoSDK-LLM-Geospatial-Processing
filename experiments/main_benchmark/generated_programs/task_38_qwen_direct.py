import numpy as np
import rasterio
import json

def compute_stats(raster_path):
    with rasterio.open(raster_path) as src:
        data = src.read(1).astype(np.float64)
        nodata = src.nodata

    # Elevation valid mask
    if nodata is not None:
        elev_valid = (data != nodata) & np.isfinite(data)
    else:
        elev_valid = np.isfinite(data)

    elev_values = data[elev_valid]
    n_elevation = int(elev_values.size)

    if n_elevation == 0:
        elev_mean = None
        elev_p5 = None
        elev_p50 = None
        elev_p95 = None
    else:
        elev_mean = float(np.mean(elev_values))
        elev_p5 = float(np.percentile(elev_values, 5, method='linear'))
        elev_p50 = float(np.percentile(elev_values, 50, method='linear'))
        elev_p95 = float(np.percentile(elev_values, 95, method='linear'))

    # Slope computation using Horn's 3x3 formula
    # z1 z2 z3 (north)
    # z4 z5 z6 (middle)
    # z7 z8 z9 (south)
    # gx = (z3 + 2*z6 + z9 - z1 - 2*z4 - z7) / 240
    # gy = (z1 + 2*z2 + z3 - z7 - 2*z8 - z9) / 240

    rows, cols = data.shape
    # Create a validity mask for the interior (exclude outer border)
    # For slope, any neighbor being invalid makes the center invalid
    # We need all 9 neighbors to be valid

    # Pad the valid mask to handle border
    valid_padded = np.pad(elev_valid, ((1, 1), (1, 1)), mode='constant', constant_values=False)

    # Extract neighbors for each interior pixel
    # z1 = north-west, z2 = north, z3 = north-east
    # z4 = west, z5 = center, z6 = east
    # z7 = south-west, z8 = south, z9 = south-east
    z1 = valid_padded[0:rows, 0:cols]
    z2 = valid_padded[0:rows, 1:cols+1]
    z3 = valid_padded[0:rows, 2:cols+2]
    z4 = valid_padded[1:rows+1, 0:cols]
    z5 = valid_padded[1:rows+1, 1:cols+1]
    z6 = valid_padded[1:rows+1, 2:cols+2]
    z7 = valid_padded[2:rows+2, 0:cols]
    z8 = valid_padded[2:rows+2, 1:cols+1]
    z9 = valid_padded[2:rows+2, 2:cols+2]

    # All neighbors must be valid
    all_valid = z1 & z2 & z3 & z4 & z5 & z6 & z7 & z8 & z9

    # Compute slope only where all neighbors are valid
    slope = np.full((rows, cols), np.nan, dtype=np.float64)

    if np.any(all_valid):
        # Get data values (use padded data for neighbor access)
        data_padded = np.pad(data, ((1, 1), (1, 1)), mode='constant', constant_values=0.0)

        d1 = data_padded[0:rows, 0:cols]
        d2 = data_padded[0:rows, 1:cols+1]
        d3 = data_padded[0:rows, 2:cols+2]
        d4 = data_padded[1:rows+1, 0:cols]
        d6 = data_padded[1:rows+1, 2:cols+2]
        d7 = data_padded[2:rows+2, 0:cols]
        d8 = data_padded[2:rows+2, 1:cols+1]
        d9 = data_padded[2:rows+2, 2:cols+2]

        gx = (d3 + 2.0*d6 + d9 - d1 - 2.0*d4 - d7) / 240.0
        gy = (d1 + 2.0*d2 + d3 - d7 - 2.0*d8 - d9) / 240.0

        slope_deg = np.degrees(np.arctan(np.sqrt(gx**2 + gy**2)))
        slope[all_valid] = slope_deg[all_valid]

    slope_valid = np.isfinite(slope)
    n_slope = int(np.sum(slope_valid))

    if n_slope == 0:
        slope_mean = None
        slope_ratio_1 = None
        slope_ratio_2 = None
        slope_ratio_3 = None
        slope_ratio_4 = None
    else:
        slope_values = slope[slope_valid]
        slope_mean = float(np.mean(slope_values))

        # Slope classes: [0,5), [5,15), [15,30), [30,90]
        count_1 = int(np.sum((slope_values >= 0) & (slope_values < 5)))
        count_2 = int(np.sum((slope_values >= 5) & (slope_values < 15)))
        count_3 = int(np.sum((slope_values >= 15) & (slope_values < 30)))
        count_4 = int(np.sum((slope_values >= 30) & (slope_values <= 90)))

        slope_ratio_1 = count_1 / n_slope
        slope_ratio_2 = count_2 / n_slope
        slope_ratio_3 = count_3 / n_slope
        slope_ratio_4 = count_4 / n_slope

    return {
        "n_elevation": n_elevation,
        "elev_mean": elev_mean,
        "elev_p5": elev_p5,
        "elev_p50": elev_p50,
        "elev_p95": elev_p95,
        "n_slope": n_slope,
        "slope_mean": slope_mean,
        "slope_ratio_1": slope_ratio_1,
        "slope_ratio_2": slope_ratio_2,
        "slope_ratio_3": slope_ratio_3,
        "slope_ratio_4": slope_ratio_4,
    }

# Process Jiangning (dsm_nj)
nj_stats = compute_stats("inputs/resource_000.tif")
nj_stats["region"] = "jiangning"

# Process Huangshan (dsm_hs)
hs_stats = compute_stats("inputs/resource_001.tif")
hs_stats["region"] = "huangshan"

# Build output table
results = [nj_stats, hs_stats]

# Write JSON output
with open("outputs/result.json", "w") as f:
    json.dump(results, f, indent=2)