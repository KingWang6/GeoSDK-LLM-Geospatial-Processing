import os

import numpy as np
import rasterio
import rasterio.features
import geopandas as gpd
import pyogrio
from shapely.geometry import shape as shapely_shape
from shapely.ops import unary_union


def horn_slope_degrees(dem, valid):
    slope = np.full(dem.shape, np.nan, dtype=np.float64)

    if dem.shape[0] < 3 or dem.shape[1] < 3:
        return slope

    z1 = dem[:-2, :-2]
    z2 = dem[:-2, 1:-1]
    z3 = dem[:-2, 2:]
    z4 = dem[1:-1, :-2]
    z5 = dem[1:-1, 1:-1]
    z6 = dem[1:-1, 2:]
    z7 = dem[2:, :-2]
    z8 = dem[2:, 1:-1]
    z9 = dem[2:, 2:]

    v1 = valid[:-2, :-2]
    v2 = valid[:-2, 1:-1]
    v3 = valid[:-2, 2:]
    v4 = valid[1:-1, :-2]
    v5 = valid[1:-1, 1:-1]
    v6 = valid[1:-1, 2:]
    v7 = valid[2:, :-2]
    v8 = valid[2:, 1:-1]
    v9 = valid[2:, 2:]

    valid_window = (
        v1 & v2 & v3 &
        v4 & v5 & v6 &
        v7 & v8 & v9
    )

    with np.errstate(invalid="ignore", divide="ignore"):
        gx = (z3 + 2.0 * z6 + z9 - z1 - 2.0 * z4 - z7) / 240.0
        gy = (z1 + 2.0 * z2 + z3 - z7 - 2.0 * z8 - z9) / 240.0
        slope_inner = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))

    slope[1:-1, 1:-1] = np.where(valid_window, slope_inner, np.nan)
    return slope


def label_components(target, slope):
    height, width = target.shape
    labels = np.zeros((height, width), dtype=np.int32)
    starts = {}
    counts = {}
    slope_sums = {}
    comp_id = 0

    rows, cols = np.nonzero(target)

    for r0, c0 in zip(rows.tolist(), cols.tolist()):
        r0 = int(r0)
        c0 = int(c0)

        if labels[r0, c0] != 0:
            continue

        comp_id += 1
        labels[r0, c0] = comp_id
        stack = [(r0, c0)]

        count = 0
        slope_sum = 0.0

        while stack:
            r, c = stack.pop()
            count += 1
            slope_sum += float(slope[r, c])

            if r > 0 and target[r - 1, c] and labels[r - 1, c] == 0:
                labels[r - 1, c] = comp_id
                stack.append((r - 1, c))

            if r + 1 < height and target[r + 1, c] and labels[r + 1, c] == 0:
                labels[r + 1, c] = comp_id
                stack.append((r + 1, c))

            if c > 0 and target[r, c - 1] and labels[r, c - 1] == 0:
                labels[r, c - 1] = comp_id
                stack.append((r, c - 1))

            if c + 1 < width and target[r, c + 1] and labels[r, c + 1] == 0:
                labels[r, c + 1] = comp_id
                stack.append((r, c + 1))

        starts[comp_id] = (r0, c0)
        counts[comp_id] = count
        slope_sums[comp_id] = slope_sum

    return labels, starts, counts, slope_sums, comp_id


def main():
    input_path = os.path.join("inputs", "resource_000.tif")
    output_path = os.path.join("outputs", "result.gpkg")

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    if os.path.exists(output_path):
        os.remove(output_path)

    with rasterio.open(input_path) as src:
        band_index = 1
        descriptions = src.descriptions
        if descriptions:
            for i, desc in enumerate(descriptions, start=1):
                if desc == "Elevation":
                    band_index = i
                    break

        dem_ma = src.read(band_index, masked=True).astype(np.float64)
        dem = dem_ma.filled(np.nan)

        valid = np.isfinite(dem)
        if np.ma.isMaskedArray(dem_ma):
            valid &= ~np.ma.getmaskarray(dem_ma)

        transform = src.transform
        raster_crs = src.crs

    slope = horn_slope_degrees(dem, valid)
    target = np.isfinite(slope) & (slope >= 25.0)

    labels, starts, counts, slope_sums, ncomp = label_components(target, slope)

    retained = [
        cid for cid in range(1, ncomp + 1)
        if counts.get(cid, 0) >= 20
    ]
    retained.sort(key=lambda cid: starts[cid])

    map_label = np.zeros(ncomp + 1, dtype=np.int32)
    stats = {}

    for new_id, cid in enumerate(retained, start=1):
        map_label[cid] = new_id
        count = counts[cid]
        stats[new_id] = (count, slope_sums[cid] / float(count))

    if ncomp > 0:
        final_labels = map_label[labels]
    else:
        final_labels = np.zeros_like(labels)

    pixel_area = float(abs(transform.a * transform.e - transform.b * transform.d))
    if pixel_area <= 0.0:
        pixel_area = 900.0

    geoms_by_pid = {}

    if final_labels.size > 0:
        for geom_obj, value in rasterio.features.shapes(
            final_labels,
            mask=(final_labels > 0),
            transform=transform,
            connectivity=4,
        ):
            pid = int(value)
            if pid <= 0:
                continue

            if isinstance(geom_obj, dict):
                geom = shapely_shape(geom_obj)
            else:
                geom = geom_obj

            geoms_by_pid.setdefault(pid, []).append(geom)

    output_crs = raster_crs if raster_crs is not None else "EPSG:32650"
    rows = []

    for pid in range(1, len(retained) + 1):
        geoms = geoms_by_pid.get(pid)
        if not geoms:
            continue

        geom = geoms[0] if len(geoms) == 1 else unary_union(geoms)
        count, mean_slope = stats[pid]

        rows.append({
            "patch_id": int(pid),
            "pixel_count": int(count),
            "area_m2": float(count * pixel_area),
            "mean_slope_deg": float(mean_slope),
            "geometry": geom,
        })

    if rows:
        gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=output_crs)
        gdf = gdf.sort_values("patch_id").reset_index(drop=True)
    else:
        gdf = gpd.GeoDataFrame(
            {
                "patch_id": np.array([], dtype=np.int32),
                "pixel_count": np.array([], dtype=np.int32),
                "area_m2": np.array([], dtype=np.float64),
                "mean_slope_deg": np.array([], dtype=np.float64),
            },
            geometry=gpd.GeoSeries([], crs=output_crs),
            crs=output_crs,
        )

    gdf = gdf[
        [
            "patch_id",
            "pixel_count",
            "area_m2",
            "mean_slope_deg",
            "geometry",
        ]
    ]

    if len(gdf) == 0:
        pyogrio.write_dataframe(
            gdf,
            output_path,
            layer="result",
            driver="GPKG",
            geometry_type="Polygon",
        )
    else:
        pyogrio.write_dataframe(
            gdf,
            output_path,
            layer="result",
            driver="GPKG",
        )


if __name__ == "__main__":
    main()