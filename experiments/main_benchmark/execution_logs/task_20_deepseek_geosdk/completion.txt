roads = geo.vector("campus_roads")
campus = geo.vector("campus")
sports = geo.vector("sports")

roads_utm = roads.reproject("EPSG:32650")
campus_utm = campus.reproject("EPSG:32650")
sports_utm = sports.reproject("EPSG:32650")

samples = roads_utm.sample_lines(campus_utm, 25.0, id_field="source_id")

nearest_sports = samples.nearest(
    sports_utm,
    k=1,
    id_field="source_id",
    exclude_self=False,
    prefix="nearest",
    connections=False
)

renamed = nearest_sports.rename_properties(
    ["nearest_id", "nearest_distance"],
    ["sport_id", "distance_m"]
)

result = renamed.select_properties(
    "source_id",
    "part_id",
    "chainage_m",
    "sport_id",
    "distance_m"
)