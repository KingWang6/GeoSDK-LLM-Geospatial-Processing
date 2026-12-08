district = geo.vector("district")
metro = geo.vector("metro")

district = district.reproject("EPSG:32650")
metro = metro.reproject("EPSG:32650")

buffers = metro.buffer(1000)
clipped = buffers.clip(district)

clipped = clipped.measure("total_m2", "area")
clipped = clipped.overlap_area(clipped, "overlap_m2", exclude_matching="source_id")
clipped = clipped.calculate("exclusive_m2", "subtract", "total_m2", "overlap_m2")

result = clipped.select_properties("source_id", "total_m2", "overlap_m2", "exclusive_m2")