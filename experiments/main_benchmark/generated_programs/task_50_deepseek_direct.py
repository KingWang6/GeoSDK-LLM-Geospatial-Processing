import os
import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape, Polygon, MultiPolygon, GeometryCollection
from shapely.ops import unary_union


def _as_multipolygon(geom):
    if geom.is_empty:
        return MultiPolygon([])
    if isinstance(geom, MultiPolygon):
        return geom
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    if isinstance(geom, GeometryCollection):
        polygons = []
        for part in geom.geoms:
            if isinstance(part, Polygon):
                polygons.append(part)
            elif isinstance(part, MultiPolygon):
                polygons.extend(list(part.geoms))
        return MultiPolygon(polygons)
    return MultiPolygon([geom])


def main():
    input_path = "inputs/resource_000.tif"
    output_path = "outputs/result.gpkg"

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    if os.path.exists(output_path):
        os.remove(output_path)

    with rasterio.open(input_path) as src:
        arr = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs if src.crs is not None else "EPSG:32649"

        data = np.ma.getdata(arr)
        valid = ~np.ma.getmaskarray(arr)
        valid &= np.isfinite(data)

        if src.nodata is not None:
            nodata = src.nodata
            if isinstance(nodata, (float, np.floating)) and np.isnan(nodata):
                valid &= ~np.isnan(data)
            else:
                valid &= data != nodata

        labels = np.zeros(data.shape, dtype=np.uint8)
        high = valid & (data >= 1100.0)
        labels[valid] = 0
        labels[high] = 1

        counts = {
            0: int(np.count_nonzero(valid & (labels == 0))),
            1: int(np.count_nonzero(labels == 1)),
        }

        parts = {0: [], 1: []}
        for geom_json, value in shapes(
            labels,
            mask=valid,
            transform=transform,
            connectivity=4,
        ):
            cls = int(value)
            if cls in parts:
                parts[cls].append(shape(geom_json))

        pixel_area = abs(
            transform.a * transform.e - transform.b * transform.d
        )

    rows = []
    for elevation_class in (0, 1):
        if counts[elevation_class] == 0 or not parts[elevation_class]:
            continue

        merged = unary_union(parts[elevation_class])
        merged = _as_multipolygon(merged)

        rows.append(
            {
                "elevation_class": int(elevation_class),
                "pixel_count": int(counts[elevation_class]),
                "area_m2": float(counts[elevation_class] * pixel_area),
                "geometry": merged,
            }
        )

    gdf = gpd.GeoDataFrame(
        rows,
        columns=["elevation_class", "pixel_count", "area_m2", "geometry"],
        geometry="geometry",
        crs=crs,
    )

    gdf.to_file(
        output_path,
        layer="result",
        driver="GPKG",
        index=False,
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()