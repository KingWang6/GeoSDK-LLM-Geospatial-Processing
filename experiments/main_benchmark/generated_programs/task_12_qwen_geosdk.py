campus = geo.vector("campus")
sports = geo.vector("sports")
green = geo.vector("green")
water = geo.vector("water")

campus = campus.reproject("EPSG:32650")
sports = sports.reproject("EPSG:32650")
green = green.reproject("EPSG:32650")
water = water.reproject("EPSG:32650")

green_in_campus = green.clip(campus)
water_in_campus = water.clip(campus)

sports_buffer = sports.buffer(50)
sports_buffer = sports_buffer.overlap_area(green_in_campus, "green50_m2")

sports_nearest = sports.nearest(water_in_campus, k=1, id_field="source_id", prefix="nearest")

result = sports_nearest.join(sports_buffer, on=["source_id"], fields=["green50_m2"])
result = result.rename_properties(["nearest_id", "nearest_distance"], ["nearest_water_id", "water_dist_m"])
result = result.select_properties("source_id", "green50_m2", "nearest_water_id", "water_dist_m")