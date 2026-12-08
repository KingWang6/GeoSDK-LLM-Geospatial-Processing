roads = geo.vector("campus_roads")
campus = geo.vector("campus")
sports = geo.vector("sports")

roads_utm = roads.reproject("EPSG:32650")
campus_utm = campus.reproject("EPSG:32650")
sports_utm = sports.reproject("EPSG:32650")

sports_buffer = sports_utm.buffer(100)

roads_campus = roads_utm.clip(campus_utm)
roads_campus = roads_campus.measure("inside_length_m", "length")

roads_near = roads_campus.clip(sports_buffer)
roads_near = roads_near.measure("near_sport_length_m", "length")

near_attr = roads_near.select_properties("source_id", "near_sport_length_m")
roads_joined = roads_campus.join(near_attr, ["source_id"], ["near_sport_length_m"])
roads_joined = roads_joined.calculate("near_ratio", "divide", "near_sport_length_m", "inside_length_m")
roads_nonzero = roads_joined.filter("inside_length_m", "gt", 0)
result = roads_nonzero.select_properties("source_id", "inside_length_m", "near_sport_length_m", "near_ratio")