import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio import features
import shapely


def main():
    landuse_path = "inputs/resource_000.gpkg"
    dem_path = "inputs/resource_001.tif"
    output_path = "outputs/result.gpkg"

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Load landuse polygons
    gdf = gpd.read_file(landuse_path, engine="pyogrio")
    if "source_id" not in gdf.columns:
        gdf["source_id"] = np.arange(1, len(gdf) + 1, dtype=int)
    gdf = gdf[["source_id", "landuse", "geometry"]]

    with rasterio.open(dem_path) as src:
        dem = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs
        h, w = dem.shape

        # Pad with masked (NoData) values so edge windows are invalid
        pad = np.ma.empty((h + 2, w + 2), dtype=dem.dtype)
        pad.mask = True
        pad[1:-1, 1:-1] = dem

        windows = np.empty((h, w, 9), dtype=dem.dtype)
        masks = np.empty((h, w, 9), dtype=bool)
        idx = 0
        for dy in range(3):
            for dx in range(3):
                windows[:, :, idx] = pad[dy : dy + h, dx : dx + w]
                masks[:, :, idx] = pad.mask[dy : dy + h, dx : dx + w]
                idx += 1

        valid_all = ~np.any(masks, axis=2)
        fill_val = src.nodata if src.nodata is not None else 0
        windows_filled = np.where(masks, fill_val, windows)

        max_win = np.max(windows_filled, axis=2)
        min_win = np.min(windows_filled, axis=2)
        relief = np.where(
            valid_all,
            max_win.astype(np.float64) - min_win.astype(np.float64),
            np.nan,
        )

        # Rasterize source_id using pixel centers (all_touched=False)
        shapes = []
        for geom, sid in zip(gdf.geometry, gdf.source_id):
            if not geom.is_valid:
                geom = shapely.make_valid(geom)
            shapes.append((geom, int(sid)))

        zone_arr = features.rasterize(
            shapes,
            out_shape=(h, w),
            fill=0,
            transform=transform,
            dtype=np.int32,
            all_touched=False,
        )

    # Zonal statistics by valid relief pixel centers
    valid_mask = ~np.isnan(relief)
    zones = zone_arr[valid_mask]
    values = relief[valid_mask]
    inside = zones > 0
    zones = zones[inside]
    values = values[inside]

    stats = (
        pd.DataFrame({"zone": zones, "relief": values})
        .groupby("zone", as_index=False)
        .agg(
            relief_count=("relief", "size"),
            mean_relief_m=("relief", "mean"),
        )
    )

    result = gdf.merge(
        stats, left_on="source_id", right_on="zone", how="left"
    )
    result["relief_count"] = result["relief_count"].fillna(0).astype(int)
    result = result.drop(columns=["zone"])
    result = result[
        ["source_id", "landuse", "relief_count", "mean_relief_m", "geometry"]
    ]

    if result.crs is None:
        result.set_crs(crs if crs is not None else "EPSG:32649", inplace=True)

    if os.path.exists(output_path):
        os.remove(output_path)

    result.to_file(
        output_path,
        driver="GPKG",
        layer="result",
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()