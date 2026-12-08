district = geo.vector("district").reproject("EPSG:32650")
metro = geo.vector("metro").reproject("EPSG:32650")
bus_stops = geo.vector("bus_stops").reproject("EPSG:32650")

bus_buffers = bus_stops.buffer(300)
metro_buffers = metro.buffer(800)

bus_zone = bus_buffers.dissolve()
metro_zone = metro_buffers.dissolve()

bus_in_district = bus_zone.clip(district)
metro_in_district = metro_zone.clip(district)

both = bus_in_district.clip(metro_in_district)
bus_only = bus_in_district.difference(metro_in_district)
metro_only = metro_in_district.difference(bus_in_district)
neither = district.difference(bus_in_district).difference(metro_in_district)

both = both.set_property("category", "both")
bus_only = bus_only.set_property("category", "bus_only")
metro_only = metro_only.set_property("category", "metro_only")
neither = neither.set_property("category", "neither")

combined = bus_only.concat(metro_only).concat(both).concat(neither)
combined = combined.measure("area_m2", "area")

district_area = district.measure("district_area", "area")
combined = combined.join(district_area, on=[], fields=["district_area"])
combined = combined.calculate("district_ratio", "divide", "area_m2", "district_area")

result = combined.select_properties("category", "area_m2", "district_ratio")