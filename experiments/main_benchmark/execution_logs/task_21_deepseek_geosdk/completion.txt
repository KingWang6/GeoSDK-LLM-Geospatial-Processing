green = geo.vector("green")
campus = geo.vector("campus")
sports = geo.vector("sports")

green_renamed = green.rename_properties(["source_id"], ["input_source_id"])
green_rows = green_renamed.row_id(field="source_id", start=0)

green_utm = green_rows.reproject("EPSG:32650")
campus_utm = campus.reproject("EPSG:32650")
sports_utm = sports.reproject("EPSG:32650")

green_clipped = green_utm.clip(campus_utm)
green_clipped_area = green_clipped.measure("green_area_m2", "area")
green_keep = green_clipped_area.filter("green_area_m2", "gt", 0.0)

sports_buffered = sports_utm.buffer(50.0)
sports_union = sports_buffered.dissolve()

green_overlap = green_keep.overlap_area(sports_union, "near_sport_area_m2")
green_ratio = green_overlap.calculate("near_ratio", "divide", "near_sport_area_m2", "green_area_m2")

green_nearest = green_ratio.nearest(sports_utm, k=1, prefix="nearest_sport")
green_nearest_named = green_nearest.rename_properties(["nearest_sport_distance"], ["nearest_sport_m"])

result = green_nearest_named.select_properties("source_id", "green_area_m2", "near_sport_area_m2", "near_ratio", "nearest_sport_m")