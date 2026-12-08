district_raw = geo.vector("district")
metro_raw = geo.vector("metro")
bus_raw = geo.vector("bus_stops")

district = district_raw.reproject("EPSG:32650")
metro = metro_raw.reproject("EPSG:32650")
bus = bus_raw.reproject("EPSG:32650")

district_union = district.dissolve()
bus_buffered = bus.buffer(300)
metro_buffered = metro.buffer(800)
bus_union = bus_buffered.dissolve()
metro_union = metro_buffered.dissolve()

bus_inside = bus_union.clip(district_union)
metro_inside = metro_union.clip(district_union)

bus_only_geom = bus_inside.difference(metro_inside)
metro_only_geom = metro_inside.difference(bus_inside)
both_geom = bus_inside.clip(metro_inside)
both_zones = bus_inside.concat(metro_inside)
neither_geom = district_union.difference(both_zones)

bus_only = bus_only_geom.set_property("category", "bus_only")
metro_only = metro_only_geom.set_property("category", "metro_only")
both = both_geom.set_property("category", "both")
neither = neither_geom.set_property("category", "neither")

bus_only = bus_only.measure("area_m2", "area")
metro_only = metro_only.measure("area_m2", "area")
both = both.measure("area_m2", "area")
neither = neither.measure("area_m2", "area")

categories = bus_only.concat(metro_only)
categories = categories.concat(both)
categories = categories.concat(neither)

district_area = district_union.measure("district_area_m2", "area")
categories = categories.join(district_area, [], ["district_area_m2"])
categories = categories.calculate("district_ratio", "divide", "area_m2", "district_area_m2")
result = categories.select_properties("category", "area_m2", "district_ratio")