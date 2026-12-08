district = geo.vector("district")
metro = geo.vector("metro")
bus_stops = geo.vector("bus_stops")

district = district.reproject("EPSG:32650")
metro = metro.reproject("EPSG:32650")
bus_stops = bus_stops.reproject("EPSG:32650")

district = district.spatial_count(metro, field="metro_records")
district = district.spatial_count(bus_stops, field="bus_records")
district = district.spatial_count(bus_stops, field="bus_unique_xy", unique_by="xy_id")

result = district