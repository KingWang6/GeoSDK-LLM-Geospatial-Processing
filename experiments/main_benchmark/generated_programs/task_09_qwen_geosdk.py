campus = geo.vector("campus").reproject("EPSG:32650")
green = geo.vector("green").reproject("EPSG:32650")
water = geo.vector("water").reproject("EPSG:32650")
bare = geo.vector("bare").reproject("EPSG:32650")
sports = geo.vector("sports").reproject("EPSG:32650")

campus_dissolved = campus.dissolve()

green_clipped = green.clip(campus).dissolve()
green_clipped = green_clipped.measure("area_m2", "area")
green_clipped = green_clipped.set_property("category", "green")

water_clipped = water.clip(campus).dissolve()
water_clipped = water_clipped.measure("area_m2", "area")
water_clipped = water_clipped.set_property("category", "water")

bare_clipped = bare.clip(campus).dissolve()
bare_clipped = bare_clipped.measure("area_m2", "area")
bare_clipped = bare_clipped.set_property("category", "bare")

sports_clipped = sports.clip(campus).dissolve()
sports_clipped = sports_clipped.measure("area_m2", "area")
sports_clipped = sports_clipped.set_property("category", "sports")

all_union = green_clipped.concat(water_clipped).concat(bare_clipped).concat(sports_clipped).dissolve()

remaining = campus_dissolved.difference(all_union)
remaining = remaining.measure("area_m2", "area")
remaining = remaining.set_property("category", "remaining")

result = green_clipped.concat(water_clipped).concat(bare_clipped).concat(sports_clipped).concat(remaining)

campus_area = campus_dissolved.measure("campus_area", "area")
result = result.join(campus_area, on=[], fields=["campus_area"])
result = result.calculate("campus_ratio", "divide", "area_m2", "campus_area")
result = result.select_properties("category", "area_m2", "campus_ratio")