metro = geo.vector("metro")
bus_stops = geo.vector("bus_stops")

metro = metro.reproject("EPSG:32650")
bus_stops = bus_stops.reproject("EPSG:32650")

metro = metro.spatial_count(bus_stops, field="bus500_records", distance=500)
metro = metro.spatial_count(bus_stops, field="bus500_unique_xy", unique_by="xy_id", distance=500)
metro = metro.nearest(bus_stops, k=1, id_field="source_id", exclude_self=False, prefix="nearest")

metro = metro.rename_properties(["nearest_id", "nearest_distance"], ["nearest_bus_id", "nearest_bus_m"])

result = metro.select_properties("source_id", "bus500_records", "bus500_unique_xy", "nearest_bus_id", "nearest_bus_m")