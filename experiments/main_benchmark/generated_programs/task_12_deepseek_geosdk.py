campus = geo.vector("campus")
sports = geo.vector("sports")
green = geo.vector("green")
water = geo.vector("water")

campus_m = campus.reproject("EPSG:32650")
sports_m = sports.reproject("EPSG:32650")
green_m = green.reproject("EPSG:32650")
water_m = water.reproject("EPSG:32650")

green_campus = green_m.clip(campus_m)
water_campus = water_m.clip(campus_m)
water_inside = water_campus.spatial_filter(campus_m, predicate="intersects")

sports_buffer = sports_m.buffer(50)
buffer_green = sports_buffer.overlap_area(green_campus, field="green50_m2")
buffer_green_props = buffer_green.select_properties("source_id", "green50_m2")
sports_green = sports_m.join(buffer_green_props, on=["source_id"], fields=["green50_m2"])

sports_nearest = sports_green.nearest(water_inside, k=1, id_field="source_id", exclude_self=False, prefix="nearest", connections=False)
sports_named = sports_nearest.rename_properties(["nearest_id", "nearest_distance"], ["nearest_water_id", "water_dist_m"])
result = sports_named.select_properties("source_id", "green50_m2", "nearest_water_id", "water_dist_m")