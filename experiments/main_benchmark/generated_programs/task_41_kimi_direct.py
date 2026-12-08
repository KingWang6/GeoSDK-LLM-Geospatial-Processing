import os
import geopandas as gpd
import pandas as pd

def main():
    blocks_path = "inputs/resource_000.gpkg"
    parcels_path = "inputs/resource_001.gpkg"
    output_path = "outputs/result.gpkg"

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    blocks = gpd.read_file(blocks_path)
    parcels = gpd.read_file(parcels_path)

    target_crs = "EPSG:32616"
    if blocks.crs is None:
        blocks.set_crs(target_crs, inplace=True)
    else:
        blocks = blocks.to_crs(target_crs)

    if parcels.crs is None:
        parcels.set_crs(target_crs, inplace=True)
    else:
        parcels = parcels.to_crs(target_crs)

    parcels["landuse_num"] = pd.to_numeric(parcels["landuse"], errors="coerce")
    code1_parcels = parcels[parcels["landuse_num"] == 1].copy()

    blocks["block_area_m2"] = blocks.geometry.area

    if code1_parcels.empty:
        blocks["code1_count"] = 0
    else:
        joined = gpd.sjoin(
            blocks[["source_id", "geometry"]],
            code1_parcels[["geometry"]],
            predicate="intersects",
            how="inner",
        )
        counts = joined.groupby("source_id").size()
        blocks["code1_count"] = blocks["source_id"].map(counts).fillna(0).astype(int)

    result = blocks[["source_id", "block_area_m2", "code1_count", "geometry"]].copy()
    result = result.reset_index(drop=True)

    result.to_file(output_path, driver="GPKG", layer="result")

if __name__ == "__main__":
    main()