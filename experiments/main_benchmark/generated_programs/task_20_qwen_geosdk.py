roads = geo.vector("campus_roads")
campus = geo.vector("campus")
sports = geo.vector("sports")

roads = roads.reproject("EPSG:32650")
campus = campus.reproject("EPSG:32650")
sports = sports.reproject("EPSG:32650")

clipped = roads.clip(campus)
sampled = clipped.sample_lines(campus, 25.0)

nearest = sampled.nearest(sports, k=1, id_field="source_id", prefix="nearest")

nearest = nearest.rename_properties(["nearest_id", "nearest_distance"], ["sport_id", "distance_m"])
result = nearest.select_properties("source_id", "part_id", "chainage_m", "sport_id", "distance_m")