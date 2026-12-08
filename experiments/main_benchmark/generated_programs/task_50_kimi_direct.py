import os
import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape, MultiPolygon


def main():
    input_path = "inputs/resource_000.tif"
    output_path = "outputs/result.gpkg"
    threshold = 1100.0

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with rasterio.open(input_path) as src:
        band = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs
        data = band.data
        valid = ~band.mask

        class_arr = np.full(data.shape, 255, dtype=np.uint8)
        class_arr[valid] = (data[valid] >= threshold).astype(np.uint8)

        records = []
        for geom, val in shapes(
            class_arr, mask=valid, connectivity=4, transform=transform
        ):
            records.append(
                {
                    "elevation_class": int(val),
                    "geometry": shape(geom),
                }
            )

        gdf = gpd.GeoDataFrame(records, crs=crs)
        dissolved = gdf.dissolve(by="elevation_class", as_index=False)

        pixel_area = abs(transform.a * transform.e)
        counts = {
            0: int(np.count_nonzero(valid & (class_arr == 0))),
            1: int(np.count_nonzero(valid & (class_arr == 1))),
        }

        dissolved["pixel_count"] = dissolved["elevation_class"].map(counts).astype(int)
        dissolved["area_m2"] = dissolved["pixel_count"] * pixel_area

        dissolved = dissolved[
            ["elevation_class", "pixel_count", "area_m2", "geometry"]
        ]
        dissolved = dissolved.sort_values("elevation_class").reset_index(drop=True)

        def to_multi(geom):
            if geom is None or geom.is_empty:
                return geom
            if geom.geom_type == "Polygon":
                return MultiPolygon([geom])
            if geom.geom_type == "MultiPolygon":
                return geom
            polys = [
                g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")
            ]
            return MultiPolygon(polys) if polys else geom

        dissolved["geometry"] = dissolved["geometry"].apply(to_multi)

        dissolved.to_file(output_path, driver="GPKG", layer="result")


if __name__ == "__main__":
    main()