roads = geo.vector("campus_roads")
campus = geo.vector("campus")
sports = geo.vector("sports")

roads = roads.reproject("EPSG:32650")
campus = campus.reproject("EPSG:32650")
sports = sports.reproject("EPSG:32650")

roads_in_campus = roads.clip(campus)
roads_in_campus = roads_in_campus.measure("inside_length_m", "length")

sports_buffer = sports.buffer(100)
sports_union = sports_buffer.dissolve()

roads_near = roads_in_campus.clip(sports_union)
roads_near = roads_near.measure("near_sport_length_m", "length")

result = roads_in_campus.join(roads_near, on=["source_id"], fields=["near_sport_length_m"])
result = result.calculate("near_ratio", "divide", "near_sport_length_m", "inside_length_m")
result = result.filter("inside_length_m", "gt", 0)
result = result.select_properties("source_id", "inside_length_m", "near_sport_length_m", "near_ratio")