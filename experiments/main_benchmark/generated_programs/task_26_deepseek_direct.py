import os

import geopandas as gpd
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

TARGET_CRS = "EPSG:32650"


def read_projected(path):
    gdf = gpd.read_file(path, engine="pyogrio")
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf.to_crs(TARGET_CRS)


def union_geometries(gdf):
    geoms = [
        geom
        for geom in gdf.geometry
        if geom is not None and not geom.is_empty
    ]
    if not geoms:
        return Polygon()
    return unary_union(geoms)


def main():
    campus = read_projected("inputs/resource_000.gpkg")
    sports = read_projected("inputs/resource_001.gpkg")
    green = read_projected("inputs/resource_002.gpkg")

    campus_valid = campus[
        campus.geometry.notna() & ~campus.geometry.is_empty
    ]
    if campus_valid.empty:
        raise ValueError("Campus layer contains no valid geometries")

    minx, miny, maxx, maxy = campus_valid.total_bounds
    midx = (minx + maxx) / 2.0
    midy = (miny + maxy) / 2.0

    cells = []
    grid_ids = []
    grid_id = 1

    # North-to-south rows, west-to-east within each row.
    for y0, y1 in ((midy, maxy), (miny, midy)):
        for x0, x1 in ((minx, midx), (midx, maxx)):
            cells.append(box(x0, y0, x1, y1))
            grid_ids.append(grid_id)
            grid_id += 1

    campus_union = union_geometries(campus)
    sport_union = union_geometries(sports)
    green_union = union_geometries(green)

    records = []

    for gid, cell in zip(grid_ids, cells):
        clipped = cell.intersection(campus_union)

        if clipped.is_empty:
            output_geometry = Polygon()
            campus_area = 0.0
            sport_area = 0.0
            green_area = 0.0
        else:
            output_geometry = clipped
            campus_area = float(clipped.area)

            sport_area = float(clipped.intersection(sport_union).area)
            green_area = float(clipped.intersection(green_union).area)

        records.append(
            {
                "grid_id": gid,
                "campus_area_m2": campus_area,
                "sport_area_m2": sport_area,
                "green_area_m2": green_area,
                "geometry": output_geometry,
            }
        )

    result = gpd.GeoDataFrame(
        records,
        geometry="geometry",
        crs=TARGET_CRS,
    )
    result = result[
        [
            "grid_id",
            "campus_area_m2",
            "sport_area_m2",
            "green_area_m2",
            "geometry",
        ]
    ]
    result["grid_id"] = result["grid_id"].astype("int64")
    result["campus_area_m2"] = result["campus_area_m2"].astype("float64")
    result["sport_area_m2"] = result["sport_area_m2"].astype("float64")
    result["green_area_m2"] = result["green_area_m2"].astype("float64")

    out_path = "outputs/result.gpkg"
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    if os.path.exists(out_path):
        os.remove(out_path)

    result.to_file(
        out_path,
        layer="grid_areas",
        driver="GPKG",
        engine="pyogrio",
    )


if __name__ == "__main__":
    main()