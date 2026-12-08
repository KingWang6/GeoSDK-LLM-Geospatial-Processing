roads = geo.vector("campus_roads")
green = geo.vector("green")
campus = geo.vector("campus")

roads_utm = roads.reproject("EPSG:32650")
green_utm = green.reproject("EPSG:32650")
campus_utm = campus.reproject("EPSG:32650")

roads_in = roads_utm.clip(campus_utm)
roads_in_measured = roads_in.measure("total_m", "length")
roads_inside = roads_in_measured.filter("total_m", "gt", 0)

green_in = green_utm.clip(campus_utm)
green_buffer = green_in.buffer(50)
green_buffer_union = green_buffer.dissolve()

roads_near_geom = roads_inside.clip(green_buffer_union)
roads_near_measured = roads_near_geom.measure("near_green_m", "length")
near_attrs = roads_near_measured.select_properties("source_id", "near_green_m")

roads_joined = roads_inside.join(near_attrs, ["source_id"], ["near_green_m"])
roads_outside = roads_joined.calculate("outside_m", "subtract", "total_m", "near_green_m")
roads_ratio = roads_outside.calculate("near_ratio", "divide", "near_green_m", "total_m")
result = roads_ratio.select_properties("source_id", "total_m", "near_green_m", "outside_m", "near_ratio")