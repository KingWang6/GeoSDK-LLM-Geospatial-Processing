campus = geo.vector("campus")
campus_roads = geo.vector("campus_roads")
green = geo.vector("green")

campus = campus.reproject("EPSG:32650")
campus_roads = campus_roads.reproject("EPSG:32650")
green = green.reproject("EPSG:32650")

roads_in_campus = campus_roads.clip(campus)
roads_in_campus = roads_in_campus.measure("total_m", "length")
roads_in_campus = roads_in_campus.filter("total_m", "gt", 0)

green_in_campus = green.clip(campus)
green_buffer = green_in_campus.buffer(50)

roads_near = roads_in_campus.clip(green_buffer)
roads_near = roads_near.measure("near_green_m", "length")

roads_outside = roads_in_campus.difference(green_buffer)
roads_outside = roads_outside.measure("outside_m", "length")

result = roads_in_campus.join(roads_near, on=["source_id"], fields=["near_green_m"])
result = result.join(roads_outside, on=["source_id"], fields=["outside_m"])
result = result.calculate("near_ratio", "divide", "near_green_m", "total_m")