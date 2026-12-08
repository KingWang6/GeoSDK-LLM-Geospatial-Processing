import os
import geopandas as gpd


def main():
    os.makedirs("outputs", exist_ok=True)

    # Load registered vector inputs
    district = gpd.read_file("inputs/resource_000.gpkg")
    metro = gpd.read_file("inputs/resource_001.gpkg")

    # Reproject to EPSG:32650 for planar metric operations
    district_32650 = district.to_crs("EPSG:32650")
    metro_32650 = metro.to_crs("EPSG:32650")

    # 1000 m planar buffer per metro station
    buffered = metro_32650.copy()
    buffered["geometry"] = buffered.geometry.buffer(1000.0)

    # Clip to Jiangning boundary (district union), preserving every station row
    district_union = district_32650.unary_union
    clipped = buffered.copy()
    clipped["geometry"] = clipped.geometry.intersection(district_union)

    # Total area of the clipped buffer
    clipped["total_m2"] = clipped.geometry.area

    # Overlap area with the union of all *other* stations' clipped buffers
    overlap_m2 = []
    for _, row in clipped.iterrows():
        others = clipped[clipped["source_id"] != row["source_id"]]
        others_union = others.unary_union
        overlap_m2.append(row.geometry.intersection(others_union).area)
    clipped["overlap_m2"] = overlap_m2

    # Exclusive area belonging only to this station
    clipped["exclusive_m2"] = clipped["total_m2"] - clipped["overlap_m2"]

    # Keep only required fields and geometry
    result = clipped[["source_id", "total_m2", "overlap_m2", "exclusive_m2", "geometry"]]

    # Write single-layer GeoPackage in EPSG:32650
    result.to_file("outputs/result.gpkg", driver="GPKG", crs="EPSG:32650")


if __name__ == "__main__":
    main()