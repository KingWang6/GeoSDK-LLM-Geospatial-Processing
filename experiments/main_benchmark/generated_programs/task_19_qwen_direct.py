import numpy as np
import geopandas as gpd
import rasterio
from shapely.geometry import Point, LineString, MultiLineString
from shapely.ops import unary_union, split
from numpy.lib.stride_tricks import sliding_window_view
import os

# --- Paths ---
INPUT_BUS = "inputs/resource_000.gpkg"
INPUT_AOI = "inputs/resource_001.gpkg"
INPUT_DSM = "inputs/resource_002.tif"
OUTPUT = "outputs/result.gpkg"

# --- Step 1: Load DSM and compute 7×7 relief (focal max − focal min) ---
with rasterio.open(INPUT_DSM) as src:
    dsm = src.read(1).astype(np.float64)
    nodata = src.nodata
    transform = src.transform
    height, width = dsm.shape

if nodata is not None:
    valid_mask = (dsm != nodata) & np.isfinite(dsm)
else:
    valid_mask = np.isfinite(dsm)

half = 3  # 7 // 2

dsm_for_max = np.where(valid_mask, dsm, -np.inf)
dsm_for_min = np.where(valid_mask, dsm, np.inf)

win_max = sliding_window_view(dsm_for_max, (7, 7)).max(axis=(2, 3))
win_min = sliding_window_view(dsm_for_min, (7, 7)).min(axis=(2, 3))

win_valid = sliding_window_view(valid_mask, (7, 7)).all(axis=(2, 3))
win_max[~win_valid] = np.nan
win_min[~win_valid] = np.nan

focal_max = np.full((height, width), np.nan)
focal_min = np.full((height, width), np.nan)
focal_max[half:height - half, half:width - half] = win_max
focal_min[half:height - half, half:width - half] = win_min

relief = focal_max - focal_min

# --- Step 2: Load vectors, reproject to EPSG:32650 ---
bus_gdf = gpd.read_file(INPUT_BUS).to_crs("EPSG:32650")
aoi_gdf = gpd.read_file(INPUT_AOI).to_crs("EPSG:32650")
bus_gdf['source_id'] = range(len(bus_gdf))

aoi_union = unary_union(aoi_gdf.geometry)
aoi_boundary = aoi_union.boundary

# --- Step 3: Clip lines to AOI preserving direction, sample every 90 m ---
SAMPLE_DIST = 90.0


def clip_line_to_zone(line, zone, boundary):
    """Return list of LineStrings inside zone, in original traversal order."""
    if line is None or line.is_empty or line.length == 0:
        return []
    if not line.intersects(boundary):
        mid = line.interpolate(0.5 * line.length)
        return [line] if zone.contains(mid) else []
    try:
        result = split(line, boundary)
    except Exception:
        inter = line.intersection(zone)
        if isinstance(inter, LineString) and not inter.is_empty and inter.length > 0:
            return [inter]
        if isinstance(inter, MultiLineString):
            return [g for g in inter.geoms
                    if isinstance(g, LineString) and not g.is_empty and g.length > 0]
        return []
    parts = []
    for geom in result.geoms:
        if not isinstance(geom, LineString):
            continue
        if geom.is_empty or geom.length == 0:
            continue
        mid = geom.interpolate(0.5 * geom.length)
        if zone.contains(mid):
            parts.append(geom)
    return parts


def sample_line(line, distance):
    """Sample at 0, d, 2d, … and endpoint (no duplicate)."""
    length = line.length
    if length == 0:
        return [(0.0, Point(line.coords[0]))]
    samples = []
    d = 0.0
    while d < length - 1e-9:
        samples.append((d, line.interpolate(d)))
        d += distance
    if not samples or abs(samples[-1][0] - length) > 1e-9:
        samples.append((length, line.interpolate(length)))
    return samples


all_samples = []  # (source_id, part_id, chainage_m, x, y)

for _, row in bus_gdf.iterrows():
    line = row.geometry
    source_id = int(row['source_id'])
    if line is None or line.is_empty:
        continue

    parts = clip_line_to_zone(line, aoi_union, aoi_boundary)
    if not parts:
        continue

    # Sort by oriented endpoint tuple then original index
    indexed = []
    for orig_idx, part in enumerate(parts):
        coords = list(part.coords)
        sx, sy = coords[0][0], coords[0][1]
        ex, ey = coords[-1][0], coords[-1][1]
        indexed.append((sx, sy, ex, ey, orig_idx, part))
    indexed.sort(key=lambda t: (t[0], t[1], t[2], t[3], t[4]))

    for part_id, (sx, sy, ex, ey, orig_idx, part) in enumerate(indexed):
        for chainage, pt in sample_line(part, SAMPLE_DIST):
            all_samples.append((source_id, part_id, chainage, pt.x, pt.y))

# --- Step 4: Sample relief raster at each point ---
def sample_raster_value(arr, tr, x, y):
    col = (x - tr.c) / tr.a
    row = (y - tr.f) / tr.e
    ci = int(np.floor(col))
    ri = int(np.floor(row))
    if 0 <= ci < width and 0 <= ri < height:
        v = arr[ri, ci]
        if np.isfinite(v):
            return float(v)
    return None


relief_values = [sample_raster_value(relief, transform, x, y)
                 for _, _, _, x, y in all_samples]

# --- Step 5: Compute delta_relief_7_m (adjacent difference within part) ---
delta_values = []
prev_relief = {}

for i, (source_id, part_id, chainage, x, y) in enumerate(all_samples):
    key = (source_id, part_id)
    curr = relief_values[i]
    if key not in prev_relief:
        delta_values.append(None)
    else:
        pv = prev_relief[key]
        if pv is None or curr is None:
            delta_values.append(None)
        else:
            delta_values.append(curr - pv)
    prev_relief[key] = curr

# --- Step 6: Build output GeoDataFrame ---
records = []
for i, (source_id, part_id, chainage, x, y) in enumerate(all_samples):
    records.append({
        'source_id': source_id,
        'part_id': part_id,
        'chainage_m': chainage,
        'relief_7_m': relief_values[i],
        'delta_relief_7_m': delta_values[i],
        'geometry': Point(x, y),
    })

if records:
    out_gdf = gpd.GeoDataFrame(records, crs="EPSG:32650")
else:
    out_gdf = gpd.GeoDataFrame(
        {'source_id': pd.array([], dtype='int64'),
         'part_id': pd.array([], dtype='int64'),
         'chainage_m': pd.array([], dtype='float64'),
         'relief_7_m': pd.array([], dtype='float64'),
         'delta_relief_7_m': pd.array([], dtype='float64')},
        geometry=gpd.GeoSeries([], crs="EPSG:32650"),
        crs="EPSG:32650",
    )

# --- Step 7: Write single-layer GeoPackage ---
os.makedirs("outputs", exist_ok=True)
out_gdf.to_file(OUTPUT, driver="GPKG", layer="result")