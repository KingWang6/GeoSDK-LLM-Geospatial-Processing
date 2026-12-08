green = geo.vector("green")
campus = geo.vector("campus")
sports = geo.vector("sports")

green = green.reproject("EPSG:32650")
campus = campus.reproject("EPSG:32650")
sports = sports.reproject("EPSG:32650")

green_filtered = green.spatial_filter(campus, "intersects")
green_clipped = green_filtered.clip(campus)
green_clipped = green_clipped.measure("green_area_m2", "area")
green_clipped = green_clipped.filter("green_area_m2", "gt", 0)

sports_buffer = sports.buffer(50)
green_clipped = green_clipped.overlap_area(sports_buffer, "near_sport_area_m2")

green_clipped = green_clipped.nearest(sports, k=1, prefix="nearest_sport")
green_clipped = green_clipped.rename_properties(["nearest_sport_distance"], ["nearest_sport_m"])

green_clipped = green_clipped.calculate("near_ratio", "divide", "near_sport_area_m2", "green_area_m2")

result = green_clipped.select_properties("source_id", "green_area_m2", "near_sport_area_m2", "near_ratio", "nearest_sport_m")