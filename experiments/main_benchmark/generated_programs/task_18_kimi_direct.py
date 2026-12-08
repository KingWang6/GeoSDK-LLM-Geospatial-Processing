import os
import math
import numpy as np
import geopandas as gpd
import rasterio
from shapely.geometry import Point, LineString
from shapely.prepared import prep

geopandas.options.io_engine = "pyogrio"

INPUT_PATHS = {
    "aoi_nj": "inputs/resource_001.gpkg",
    "bus_routes": "inputs/resource_000.gpkg",
    "img_may": "inputs/resource_002.tif",
    "img_nov": "inputs/resource_003.tif",
    "mask_pair": "inputs/resource_004.tif",
}
OUTPUT_PATH = "outputs/result.gpkg"

STEP_M = 80.0
CRS_WORK = "EPSG:32650"
DENOM_TOL = 1e-6


def project_param(p, ax, ay, bx, by):
    dx = bx - ax
    dy = by - ay
    denom = dx * dx + dy * dy
    if denom == 0.0:
        return 0.0
    t = ((p.x - ax) * dx + (p.y - ay) * dy) / denom
    return max(0.0, min(1.0, t))


def clip_line_to_polygon_ordered(line, polygon, prepared_poly):
    """Return list of (LineString part, original_chainage_at_start)."""
    if line.is_empty:
        return []

    coords = list(line.coords)
    parts = []
    current = []
    current_start_chainage = None
    total_len = 0.0
    dedup_tol = 1e-9

    for i in range(len(coords) - 1):
        ax, ay = coords[i]
        bx, by = coords[i + 1]
        dx = bx - ax
        dy = by - ay
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq == 0.0:
            continue
        seg_len = math.sqrt(seg_len_sq)

        seg = LineString([(ax, ay), (bx, by)])
        inter = polygon.boundary.intersection(seg)

        ts = [0.0, 1.0]
        if not inter.is_empty:
            geoms = []
            if inter.geom_type == "GeometryCollection":
                geoms = list(inter.geoms)
            elif inter.geom_type.startswith("Multi"):
                geoms = list(inter.geoms)
            else:
                geoms = [inter]

            for g in geoms:
                if g.geom_type == "Point":
                    ts.append(project_param(g, ax, ay, bx, by))
                elif g.geom_type == "MultiPoint":
                    for p in g.geoms:
                        ts.append(project_param(p, ax, ay, bx, by))
                # LineString intersections (coincident with boundary) are ignored

        ts = sorted(set(round(t, 10) for t in ts))

        for j in range(len(ts) - 1):
            t0 = ts[j]
            t1 = ts[j + 1]
            if t1 - t0 < 1e-9:
                continue

            mid_t = (t0 + t1) * 0.5
            mid_x = ax + mid_t * dx
            mid_y = ay + mid_t * dy

            sub_start = (ax + t0 * dx, ay + t0 * dy)
            sub_end = (ax + t1 * dx, ay + t1 * dy)

            if prepared_poly.covers(Point(mid_x, mid_y)):
                if not current:
                    current = [sub_start]
                    current_start_chainage = total_len + seg_len * t0
                last = current[-1]
                if math.hypot(last[0] - sub_end[0], last[1] - sub_end[1]) > dedup_tol:
                    current.append(sub_end)
            else:
                if current:
                    part = LineString(current)
                    if part.length > dedup_tol:
                        parts.append((part, current_start_chainage))
                    current = []
                    current_start_chainage = None

        total_len += seg_len

    if current:
        part = LineString(current)
        if part.length > dedup_tol:
            parts.append((part, current_start_chainage))

    return parts


def sample_parts(parts, step, source_id):
    """Sample each part every step meters plus endpoints."""
    def sort_key(item):
        geom = item[0]
        start = geom.coords[0]
        end = geom.coords[-1]
        return (
            round(start[0], 9),
            round(start[1], 9),
            round(end[0], 9),
            round(end[1], 9),
            item[1],
        )

    sorted_parts = sorted(parts, key=sort_key)
    rows = []

    for part_id, (part, _orig_chainage) in enumerate(sorted_parts):
        length = part.length
        if length <= 0.0:
            continue

        dists = {0.0, length}
        k = 1
        while k * step < length - 1e-9:
            dists.add(k * step)
            k += 1

        for d in sorted(dists):
            pt = part.interpolate(d)
            rows.append(
                {
                    "source_id": int(source_id),
                    "part_id": int(part_id),
                    "chainage_m": float(d),
                    "geometry": pt,
                }
            )

    return rows


def sample_raster_values(src, coords):
    if not coords:
        n_bands = src.count
        return np.empty((0, n_bands)), np.empty((0, n_bands), dtype=bool)

    samples = list(src.sample(coords, masked=True))
    stacked = np.ma.vstack(samples)
    data = np.ma.getdata(stacked)
    mask = np.ma.getmaskarray(stacked)
    return data, mask


def compute_ndvi(b4, b8, band_mask):
    denom = b8 + b4
    invalid = band_mask[:, 0] | band_mask[:, 1] | (np.abs(denom) <= DENOM_TOL)
    ndvi = np.full(b4.shape[0], np.nan, dtype=float)
    valid = ~invalid
    ndvi[valid] = (b8[valid] - b4[valid]) / denom[valid]
    return ndvi


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    if os.path.exists(OUTPUT_PATH):
        os.remove(OUTPUT_PATH)

    # Load and reproject
    routes = gpd.read_file(INPUT_PATHS["bus_routes"], engine="pyogrio")
    aoi = gpd.read_file(INPUT_PATHS["aoi_nj"], engine="pyogrio")

    routes = routes.to_crs(CRS_WORK).reset_index(drop=True)
    routes["source_id"] = routes.index.astype(int)
    aoi = aoi.to_crs(CRS_WORK)

    aoi_union = aoi.union_all()
    if not aoi_union.is_valid:
        aoi_union = aoi_union.buffer(0)
    prepared_aoi = prep(aoi_union)

    # Build sample points along clipped traversals
    sample_rows = []
    for _, row in routes.iterrows():
        geom = row.geometry
        source_id = int(row["source_id"])
        if geom is None or geom.is_empty:
            continue

        if geom.geom_type == "LineString":
            parts = clip_line_to_polygon_ordered(geom, aoi_union, prepared_aoi)
            sample_rows.extend(sample_parts(parts, STEP_M, source_id))
        elif geom.geom_type == "MultiLineString":
            for sub in geom.geoms:
                parts = clip_line_to_polygon_ordered(sub, aoi_union, prepared_aoi)
                sample_rows.extend(sample_parts(parts, STEP_M, source_id))

    if not sample_rows:
        gdf = gpd.GeoDataFrame(
            columns=["source_id", "part_id", "chainage_m",
                     "ndvi_may", "ndvi_nov", "delta_ndvi", "geometry"],
            crs=CRS_WORK,
        )
        gdf = gdf.to_crs(CRS_WORK)
        gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")
        return

    gdf = gpd.GeoDataFrame(sample_rows, crs=CRS_WORK)

    # Sample rasters at point locations
    coords = [(pt.x, pt.y) for pt in gdf.geometry]

    with rasterio.open(INPUT_PATHS["img_may"]) as may_src, \
         rasterio.open(INPUT_PATHS["img_nov"]) as nov_src, \
         rasterio.open(INPUT_PATHS["mask_pair"]) as mask_src:

        may_data, may_mask = sample_raster_values(may_src, coords)
        nov_data, nov_mask = sample_raster_values(nov_src, coords)
        mask_data, mask_mask = sample_raster_values(mask_src, coords)

        # Bands: B3=0, B4=1, B8=2
        ndvi_may = compute_ndvi(may_data[:, 1], may_data[:, 2],
                                np.column_stack((may_mask[:, 1], may_mask[:, 2])))
        ndvi_nov = compute_ndvi(nov_data[:, 1], nov_data[:, 2],
                                np.column_stack((nov_mask[:, 1], nov_mask[:, 2])))

        mask_valid = ~(mask_mask[:, 0]) & (mask_data[:, 0] == 1)

        delta = np.full(len(coords), np.nan, dtype=float)
        valid_delta = (
            ~np.isnan(ndvi_may)
            & ~np.isnan(ndvi_nov)
            & mask_valid
        )
        delta[valid_delta] = ndvi_nov[valid_delta] - ndvi_may[valid_delta]

    gdf["ndvi_may"] = [None if np.isnan(v) else float(v) for v in ndvi_may]
    gdf["ndvi_nov"] = [None if np.isnan(v) else float(v) for v in ndvi_nov]
    gdf["delta_ndvi"] = [None if np.isnan(v) else float(v) for v in delta]

    gdf = gdf[
        ["source_id", "part_id", "chainage_m",
         "ndvi_may", "ndvi_nov", "delta_ndvi", "geometry"]
    ]

    gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="result", engine="pyogrio")


if __name__ == "__main__":
    main()