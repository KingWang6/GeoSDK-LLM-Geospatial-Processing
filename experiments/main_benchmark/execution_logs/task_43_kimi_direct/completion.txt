import os
import geopandas as gpd

def main():
    districts_path = "inputs/resource_000.gpkg"
    offices_path = "inputs/resource_001.gpkg"
    output_path = "outputs/result.gpkg"

    districts = gpd.read_file(districts_path, engine="pyogrio")
    offices = gpd.read_file(offices_path, engine="pyogrio")

    districts = districts.to_crs("EPSG:32651")
    offices = offices.to_crs("EPSG:32651")

    districts["area_m2"] = districts.geometry.area

    if len(offices) > 0:
        joined = gpd.sjoin(
            offices,
            districts[["geometry"]],
            predicate="intersects",
            how="left",
        )
        counts = joined.groupby("index_right").size()
        districts["office_count"] = districts.index.map(counts).fillna(0).astype(int)
    else:
        districts["office_count"] = 0

    out = districts[["source_id", "area_m2", "office_count", "geometry"]].copy()
    out["office_count"] = out["office_count"].astype(int)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    out.to_file(
        output_path,
        driver="GPKG",
        layer="result",
        engine="pyogrio",
    )

if __name__ == "__main__":
    main()