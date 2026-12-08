district = geo.vector("district")
metro = geo.vector("metro")
bus_routes = geo.vector("bus_routes")

district = district.reproject("EPSG:32650")
metro = metro.reproject("EPSG:32650")
bus_routes = bus_routes.reproject("EPSG:32650")

clipped = bus_routes.clip(district)
clipped = clipped.measure("inside_length_m", "length")
clipped = clipped.filter("inside_length_m", "gt", 0)
clipped = clipped.spatial_count(metro, "near_metro_count", distance=100)

result = clipped