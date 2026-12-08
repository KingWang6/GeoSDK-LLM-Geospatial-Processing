import os
import numpy as np
import geopandas as gpd
import rasterio
from rasterio import features

def main():
    vector_path = "inputs/resource_000.gpkg"
    raster_path = "inputs/resource_001.tif"
    out_path = "outputs/result.gpkg"

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    # Load landuse polygons and normalize to the required CRS.
    gdf = gpd.read_file(vector_path, engine="pyogrio")
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:32649")
    else:
        gdf = gdf.to_crs("EPSG:32649")

    if "landuse" not in gdf.columns:
        raise ValueError("Input vector is missing the 'landuse' field")

    # Keep only the required attribute and geometry; assign source row IDs.
    gdf = gdf[["geometry", "landuse"]].copy()
    gdf["source_id"] = np.arange(1, len(gdf) + 1, dtype=int)

    # Load DEM and valid-data mask.
    with rasterio.open(raster_path) as src:
        dem = src.read(1, masked=True)
        transform = src.transform
        height, width = src.height, src.width

    data = dem.data
    valid = ~dem.mask & np.isfinite(data)

    # Per-polygon center-coverage zonal statistics.
    poly_mask = np.empty((height, width), dtype=bool)
    counts = []
    means = []

    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            poly_mask.fill(False)
        else:
            features.geometry_mask(
                [geom],
                out_shape=(height, width),
                transform=transform,
                all_touched=False,
                invert=True,
                out=poly_mask,
            )

        cells = poly_mask & valid
        cnt = int(cells.sum())
        counts.append(cnt)

        if cnt > 0:
            means.append(float(data[cells].mean()))
        else:
            means.append(np.nan)

    gdf["cell_count"] = np.array(counts, dtype=int)
    gdf["mean_elevation"] = np.array(means, dtype=float)

    # Final column order: required fields followed by geometry.
    gdf = gdf[["source_id", "landuse", "cell_count", "mean_elevation", "geometry"]]
    gdf = gdf.set_crs("EPSG:32649", allow_override=True)

    gdf.to_file(
        out_path,
        driver="GPKG",
        layer="result",
        engine="pyogrio",
        crs="EPSG:32649",
    )

if __name__ == "__main__":
    main()