metro = geo.vector("metro")
aoi_nj = geo.vector("aoi_nj")
bus_stops = geo.vector("bus_stops")

metro = metro.reproject("EPSG:32650")
aoi_nj = aoi_nj.reproject("EPSG:32650")
bus_stops = bus_stops.reproject("EPSG:32650")

metro_in_aoi = metro.spatial_filter(aoi_nj, predicate="within")

rings = metro_in_aoi.rings([300, 600])

rings_clipped = rings.clip(aoi_nj)

rings_counted = rings_clipped.spatial_count(bus_stops, field="record_count")

rings_final = rings_counted.spatial_count(bus_stops, field="unique_xy_count", unique_by="xy_id")

rings_final = rings_final.rename_properties(["inner_distance", "outer_distance"], ["inner_m", "outer_m"])

result = rings_final.select_properties("source_id", "ring_id", "inner_m", "outer_m", "record_count", "unique_xy_count")