district = geo.vector("district")
metro = geo.vector("metro")

metro_renamed = metro.rename_properties(["source_id"], ["orig_source_id"])
metro_id = metro_renamed.row_id(field="source_id", start=0)
metro_utm = metro_id.reproject("EPSG:32650")
district_utm = district.reproject("EPSG:32650")

buffers = metro_utm.buffer(1000)
clipped = buffers.clip(district_utm)

total = clipped.measure(field="total_m2", metric="area")
overlap = total.overlap_area(clipped, field="overlap_m2", exclude_matching="source_id")
with_exclusive = overlap.calculate(field="exclusive_m2", operation="subtract", left="total_m2", right="overlap_m2")
result = with_exclusive.select_properties("source_id", "total_m2", "overlap_m2", "exclusive_m2")