district = geo.vector("district")
bus_routes = geo.vector("bus_routes")
metro = geo.vector("metro")

district = district.reproject("EPSG:32650")
bus_routes = bus_routes.reproject("EPSG:32650")
metro = metro.reproject("EPSG:32650")

clipped = bus_routes.clip(district)
dissolved = clipped.dissolve(by=["source_id"])
dissolved = dissolved.measure("inside_length_m", "length")
result = dissolved.spatial_count(metro, "near_metro_count", unique_by="source_id", distance=400)