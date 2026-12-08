import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import rowcol
from shapely.geometry import Point, LineString, MultiLineString, GeometryCollection
from numpy.lib.stride_tricks import sliding_window_view

# ------------------------------------------------------------------
# Paths
# ------------------------------------------------------------------
BUS_ROUTES_PATH = "inputs/resource_000.gpkg"
AOI_PATH = "inputs/resource_001.gpkg"
DSM_PATH = "inputs/resource_002.tif"
OUTPUT_PATH = "outputs/result.gpkg"

TARGET_CRS = "EPSG:32650"
SAMPLE_INTERVAL = 90.0
WINDOW_SIZE = 7
HALF = WINDOW_SIZE // 2  # 3

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def flatten_linestrings(geom):
    """Recursively collect LineString parts from a geometry."""
    parts = []
    if geom is None or geom.is_empty:
        return parts
    gtype = geom.geom_type
    if gtype == "LineString":
        parts.append(geom)
    elif gtype == "MultiLineString":
        parts.extend(list(geom.geoms))
    elif gtype == "GeometryCollection":
        for g in geom.geoms:
            parts.extend(flatten_linestrings(g))
    return parts


def compute_relief_7(dsm_array):
    """
    7x7 full-window max-min relief.
    Outer HALF rings and any window containing an invalid cell become NaN.
    """
    h, w = dsm_array.shape
    pad = HALF
    padded = np.full((h + 2 * pad, w + 2 * pad), np.nan, dtype=np.float64)
    padded[pad : pad + h, pad : pad + w] = dsm_array

    windows = sliding_window_view(padded, (WINDOW_SIZE, WINDOW_SIZE))
    # windows shape: (h, w, 7, 7)

    any_nan = np.isnan(windows).any(axis=(2, 3))

    with np.errstate(invalid="ignore"):
        win_max = np.nanmax(windows, axis=(2, 3))
        win_min = np.nanmin(windows, axis=(2, 3))

    relief = np.empty((h, w), dtype=np.float64)
    relief[:] = np.nan

    valid = ~any_nan
    relief[valid] = win_max[valid] - win_min[valid]
    return relief


def sample_raster(x, y, array, transform, height, width):
    """Read the containing pixel value; return None for outside/NoData."""
    r, c = rowcol(transform, x, y)
    if 0 <= r < height and 0 <= c < width:
        v = array[r, c]
        if not np.isnan(v):
            return float(v)
    return None


# ------------------------------------------------------------------
# Load inputs
# ------------------------------------------------------------------
routes_gdf = gpd.read_file(BUS_ROUTES_PATH, engine="pyogrio")
aoi_gdf = gpd.read_file(AOI_PATH, engine="pyogrio")

# Ensure source_id is the original zero-based row number
if "source_id" not in routes_gdf.columns:
    routes_gdf["source_id"] = np.arange(len(routes_gdf), dtype=np.int64)
else:
    routes_gdf["source_id"] = routes_gdf["source_id"].astype(np.int64)

# Reproject to the working CRS (EPSG:32650)
routes_proj = routes_gdf.to_crs(TARGET_CRS)
aoi_proj = aoi_gdf.to_crs(TARGET_CRS)
aoi_union = aoi_proj.geometry.unary_union

# Make AOI valid if necessary
if hasattr(aoi_union, "is_valid") and not aoi_union.is_valid:
    if hasattr(aoi_union, "make_valid"):
        aoi_union = aoi_union.make_valid()
    else:
        aoi_union = aoi_union.buffer(0)

# ------------------------------------------------------------------
# Load DSM and compute 7x7 relief
# ------------------------------------------------------------------
with rasterio.open(DSM_PATH) as src:
    dsm_raw = src.read(1).astype(np.float64)
    nodata = src.nodata
    if nodata is not None:
        dsm_raw[dsm_raw == nodata] = np.nan
    mask = src.read_masks(1)
    dsm_raw[mask == 0] = np.nan

    transform = src.transform
    height = src.height
    width = src.width

relief_array = compute_relief_7(dsm_raw)

# ------------------------------------------------------------------
# Sample routes within AOI every 90 m
# ------------------------------------------------------------------
records = []

for _, row in routes_proj.iterrows():
    source_id = int(row["source_id"])
    line = row.geometry

    if line is None or line.is_empty:
        continue

    in_zone = line.intersection(aoi_union)
    if in_zone is None or in_zone.is_empty:
        continue

    segments = flatten_linestrings(in_zone)
    if not segments:
        continue

    # Determine each segment's start distance along the original line
    seg_infos = []
    for seg in segments:
        if seg.is_empty or len(seg.coords) == 0:
            continue
        start_pt = Point(seg.coords[0])
        start_dist = line.project(start_pt)
        end_pt = Point(seg.coords[-1])
        seg_infos.append(
            (
                start_dist,
                start_pt.x,
                start_pt.y,
                end_pt.x,
                end_pt.y,
                seg,
            )
        )

    # Sort by position along original line, then by oriented endpoints
    seg_infos.sort(key=lambda t: (t[0], t[1], t[2], t[3], t[4]))

    for part_id, (_, _, _, _, _, seg) in enumerate(seg_infos):
        length = float(seg.length)

        if length <= 0:
            # Degenerate segment: single point
            pt = Point(seg.coords[0])
            val = sample_raster(pt.x, pt.y, relief_array, transform, height, width)
            records.append(
                {
                    "source_id": source_id,
                    "part_id": part_id,
                    "chainage_m": 0.0,
                    "relief_7_m": val,
                    "delta_relief_7_m": None,
                    "geometry": pt,
                }
            )
            continue

        # Build sample distances: start, every interval, and end (no duplicate)
        dists = [0.0]
        n_full = int(length // SAMPLE_INTERVAL)
        for k in range(1, n_full + 1):
            dists.append(k * SAMPLE_INTERVAL)

        if abs(dists[-1] - length) > 1e-9:
            dists.append(length)

        part_samples = []
        for d in dists:
            pt = seg.interpolate(d)
            val = sample_raster(pt.x, pt.y, relief_array, transform, height, width)
            part_samples.append((float(d), pt, val))

        for idx, (d, pt, val) in enumerate(part_samples):
            if idx == 0:
                delta = None
            else:
                prev_val = part_samples[idx - 1][2]
                if val is not None and prev_val is not None:
                    delta = val - prev_val
                else:
                    delta = None

            records.append(
                {
                    "source_id": source_id,
                    "part_id": part_id,
                    "chainage_m": d,
                    "relief_7_m": val,
                    "delta_relief_7_m": delta,
                    "geometry": pt,
                }
            )

# ------------------------------------------------------------------
# Build output GeoDataFrame
# ------------------------------------------------------------------
if records:
    out_gdf = gpd.GeoDataFrame(
        records,
        columns=[
            "source_id",
            "part_id",
            "chainage_m",
            "relief_7_m",
            "delta_relief_7_m",
            "geometry",
        ],
        crs=TARGET_CRS,
    )
else:
    out_gdf = gpd.GeoDataFrame(
        {
            "source_id": pd.Series(dtype="int64"),
            "part_id": pd.Series(dtype="int64"),
            "chainage_m": pd.Series(dtype="float64"),
            "relief_7_m": pd.Series(dtype="float64"),
            "delta_relief_7_m": pd.Series(dtype="float64"),
            "geometry": gpd.GeoSeries(crs=TARGET_CRS),
        }
    )

# Ensure only the required fields are present
out_gdf = out_gdf[
    ["source_id", "part_id", "chainage_m", "relief_7_m", "delta_relief_7_m", "geometry"]
]

out_gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")