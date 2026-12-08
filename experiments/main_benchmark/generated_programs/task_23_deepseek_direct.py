from pathlib import Path
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union

# Input paths
METRO_PATH = Path("inputs/resource_000.gpkg")
AOI_PATH = Path("inputs/resource_001.gpkg")
BUS_PATH = Path("inputs/resource_002.gpkg")

# Output path
OUTPUT_PATH = Path("outputs/result.gpkg")
OUTPUT_CRS = "EPSG:32650"

# Ring definitions: ring_id, inner_m, outer_m
RINGS = [
    (1, 0.0, 300.0),
    (2, 300.0, 600.0),
]

# Small tolerance for exact ring boundary inclusion
DIST_TOL = 1e-9


def main():
    # Load inputs
    metro = gpd.read_file(METRO_PATH)
    aoi = gpd.read_file(AOI_PATH)
    bus = gpd.read_file(BUS_PATH)

    # Reproject to metric CRS
    metro = metro.to_crs(OUTPUT_CRS)
    aoi = aoi.to_crs(OUTPUT_CRS)
    bus = bus.to_crs(OUTPUT_CRS)

    # Build AOI union, repairing invalid geometries if necessary
    aoi_geoms = [
        geom.buffer(0)
        for geom in aoi.geometry
        if geom is not None and not geom.is_empty
    ]
    if not aoi_geoms:
        raise ValueError("AOI contains no valid geometries")
    aoi_union = unary_union(aoi_geoms)

    # Select metro stations whose centers are inside the AOI
    metro_inside = metro[metro.geometry.within(aoi_union)].copy()
    metro_inside = metro_inside.reset_index(drop=True)

    # Keep valid bus stop points only
    bus_valid = bus[
        bus.geometry.notna() & (~bus.geometry.is_empty)
    ].copy()
    bus_valid = bus_valid.reset_index(drop=True)

    records = []
    geometries = []

    for _, station in metro_inside.iterrows():
        station_geom = station.geometry
        if station_geom is None or station_geom.is_empty:
            continue

        source_id = station.get("source_id", None)
        if source_id is None:
            source_id = int(station.name)

        # Distance from station center to each bus stop
        distances = bus_valid.geometry.distance(station_geom)

        # Cumulative masks
        within_300 = distances <= (300.0 + DIST_TOL)
        within_600 = distances <= (600.0 + DIST_TOL)

        inner_rows = bus_valid.loc[within_300]
        cumulative_600_rows = bus_valid.loc[within_600]

        inner_record_count = int(len(inner_rows))
        cumulative_600_record_count = int(len(cumulative_600_rows))
        outer_record_count = cumulative_600_record_count - inner_record_count

        # Unique non-null xy_id counts
        if "xy_id" in bus_valid.columns:
            inner_unique_ids = set(inner_rows["xy_id"].dropna().tolist())
            outer_mask = within_600 & (~within_300)
            outer_rows = bus_valid.loc[outer_mask]
            outer_unique_ids = set(outer_rows["xy_id"].dropna().tolist())
            inner_unique_count = len(inner_unique_ids)
            outer_unique_count = len(outer_unique_ids)
        else:
            inner_unique_count = 0
            outer_unique_count = 0

        # Inner ring/disk: 0-300 m
        inner_geom = station_geom.buffer(300.0, quad_segs=16)

        # Outer annulus: 300-600 m
        outer_geom = station_geom.buffer(600.0, quad_segs=16).difference(inner_geom)

        for ring_id, inner_m, outer_m in RINGS:
            if ring_id == 1:
                ring_geom = inner_geom
                record_count = inner_record_count
                unique_xy_count = inner_unique_count
            else:
                ring_geom = outer_geom
                record_count = outer_record_count
                unique_xy_count = outer_unique_count

            # The ring may extend outside the AOI, but it must intersect the AOI.
            if ring_geom is None or ring_geom.is_empty:
                continue
            if not ring_geom.intersects(aoi_union):
                continue

            records.append(
                {
                    "source_id": source_id,
                    "ring_id": int(ring_id),
                    "inner_m": float(inner_m),
                    "outer_m": float(outer_m),
                    "record_count": int(record_count),
                    "unique_xy_count": int(unique_xy_count),
                }
            )
            geometries.append(ring_geom)

    columns = [
        "source_id",
        "ring_id",
        "inner_m",
        "outer_m",
        "record_count",
        "unique_xy_count",
    ]

    if records:
        result = gpd.GeoDataFrame(
            pd.DataFrame(records, columns=columns),
            geometry=geometries,
            crs=OUTPUT_CRS,
        )
    else:
        result = gpd.GeoDataFrame(
            {col: [] for col in columns},
            geometry=[],
            crs=OUTPUT_CRS,
        )

    result = result[columns + ["geometry"]]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT_PATH.exists():
        OUTPUT_PATH.unlink()

    result.to_file(
        OUTPUT_PATH,
        layer="result",
        driver="GPKG",
        index=False,
    )


if __name__ == "__main__":
    main()