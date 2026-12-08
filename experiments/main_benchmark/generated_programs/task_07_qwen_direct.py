import os
import geopandas as gpd
from shapely.ops import unary_union

# Ensure output directory exists
os.makedirs("outputs", exist_ok=True)

# Load inputs
reach15 = gpd.read_file("inputs/resource_000.gpkg")
reach30 = gpd.read_file("inputs/resource_001.gpkg")
reach45 = gpd.read_file("inputs/resource_002.gpkg")

# Reproject to EPSG:32650
crs = "EPSG:32650"
reach15 = reach15.to_crs(crs)
reach30 = reach30.to_crs(crs)
reach45 = reach45.to_crs(crs)

# Dissolve (union) each set
dissolved15 = unary_union(reach15.geometry)
dissolved30 = unary_union(reach30.geometry)
dissolved45 = unary_union(reach45.geometry)

# Compute total areas
area15 = dissolved15.area
area30 = dissolved30.area
area45 = dissolved45.area

# new_vs_earlier_m2: area of current dissolved geometry not covered by union of all earlier
# For 15 (first): new = own area
# For 30: new = area of (dissolved30 - dissolved15)
# For 45: new = area of (dissolved45 - union(dissolved15, dissolved30))
new15 = area15
new30 = dissolved30.difference(dissolved15).area
new45 = dissolved45.difference(unary_union([dissolved15, dissolved30])).area

# lost_vs_previous_m2: area of previous dissolved geometry not covered by current
# For 15 (first): lost = 0
# For 30: lost = area of (dissolved15 - dissolved30)
# For 45: lost = area of (dissolved30 - dissolved45)
lost15 = 0.0
lost30 = dissolved15.difference(dissolved30).area
lost45 = dissolved30.difference(dissolved45).area

# Build output GeoDataFrame with only required fields
records = [
    {"minutes": 15, "geometry": dissolved15, "area_m2": area15,
     "new_vs_earlier_m2": new15, "lost_vs_previous_m2": lost15},
    {"minutes": 30, "geometry": dissolved30, "area_m2": area30,
     "new_vs_earlier_m2": new30, "lost_vs_previous_m2": lost30},
    {"minutes": 45, "geometry": dissolved45, "area_m2": area45,
     "new_vs_earlier_m2": new45, "lost_vs_previous_m2": lost45},
]

gdf = gpd.GeoDataFrame(records, crs=crs)

# Write single-layer GeoPackage
gdf.to_file("outputs/result.gpkg", driver="GPKG", layer="result")