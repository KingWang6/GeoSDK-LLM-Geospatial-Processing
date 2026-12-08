import os
import numpy as np
import geopandas as gpd
import rasterio


def focal_range_complete(arr, valid, size=3):
    """3x3 complete-window max-minus-min; border or any invalid neighbor -> invalid."""
    h, w = arr.shape
    half = size // 2

    padded = np.full((h + 2 * half, w + 2 * half), np.nan, dtype=np.float64)
    padded_valid = np.zeros((h + 2 * half, w + 2 * half), dtype=bool)
    padded[half:half + h, half:half + w] = arr
    padded_valid[half:half + h, half:half + w] = valid

    maxv = np.full((h, w), -np.inf, dtype=np.float64)
    minv = np.full((h, w), np.inf, dtype=np.float64)
    count = np.zeros((h, w), dtype=np.int16)

    for dy in range(-half, half + 1):
        ys = half + dy
        for dx in range(-half, half + 1):
            xs = half + dx
            nv = padded[ys:ys + h, xs:xs + w]
            nvalid = padded_valid[ys:ys + h, xs:xs + w]

            maxv = np.maximum(maxv, np.where(nvalid, nv, -np.inf))
            minv = np.minimum(minv, np.where(nvalid, nv, np.inf))
            count += nvalid.astype(np.int16)

    complete = count == size * size
    relief = np.full((h, w), np.nan, dtype=np.float64)
    relief[complete] = maxv[complete] - minv[complete]

    return relief, complete & np.isfinite(relief)


def main():
    landuse_path = "inputs/resource_000.gpkg"
    dem_path = "inputs/resource_001.tif"
    output_path = "outputs/result.gpkg"

    gdf = gpd.read_file(landuse_path).reset_index(drop=True)
    n = len(gdf)
    geom_array = gdf.geometry.values

    if "landuse" in gdf.columns:
        landuse_values = gdf["landuse"].to_numpy()
    else:
        landuse_values = np.full(n, None, dtype=object)

    with rasterio.open(dem_path) as ds:
        elev_ma = ds.read(1, masked=True)
        elev = np.asarray(elev_ma.filled(np.nan), dtype=np.float64)
        elev_mask = np.ma.getmaskarray(elev_ma)
        valid_elev = (~elev_mask) & np.isfinite(elev)

        relief, relief_valid = focal_range_complete(elev, valid_elev, size=3)
        transform = ds.transform
        raster_crs = ds.crs

    rows, cols = np.nonzero(relief_valid)
    relief_values = relief[rows, cols]

    counts = np.zeros(n, dtype=np.int64)
    means = np.full(n, np.nan, dtype=np.float64)

    if rows.size > 0 and n > 0:
        cols_f = cols.astype(np.float64) + 0.5
        rows_f = rows.astype(np.float64) + 0.5

        xs = (
            transform.a * cols_f
            + transform.b * rows_f
            + transform.c
        )
        ys = (
            transform.d * cols_f
            + transform.e * rows_f
            + transform.f
        )

        points = gpd.GeoDataFrame(
            {"relief": relief_values},
            geometry=gpd.points_from_xy(xs, ys),
            crs=raster_crs,
        )

        polygons = gpd.GeoDataFrame(
            {"_poly_id": np.arange(n, dtype=np.int64)},
            geometry=geom_array,
            crs=gdf.crs,
        )

        joined = gpd.sjoin(
            points,
            polygons,
            how="inner",
            predicate="intersects",
        )

        if not joined.empty:
            grouped = joined.groupby("_poly_id")["relief"]
            count_series = grouped.count()
            mean_series = grouped.mean()

            idx = count_series.index.to_numpy()
            counts[idx] = count_series.to_numpy().astype(np.int64)
            means[idx] = mean_series.to_numpy().astype(np.float64)

    result = gpd.GeoDataFrame(
        {
            "source_id": np.arange(1, n + 1, dtype=np.int64),
            "landuse": landuse_values,
            "relief_count": counts,
            "mean_relief_m": means,
        },
        geometry=geom_array,
        crs=gdf.crs,
    )

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(output_path):
        os.remove(output_path)

    result.to_file(
        output_path,
        driver="GPKG",
        layer="result",
        index=False,
    )


if __name__ == "__main__":
    main()