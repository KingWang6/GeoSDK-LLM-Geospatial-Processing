district = geo.vector('district')
metro = geo.vector('metro')
bus_stops = geo.vector('bus_stops')

district_32650 = district.reproject('EPSG:32650')
metro_32650 = metro.reproject('EPSG:32650')
bus_32650 = bus_stops.reproject('EPSG:32650')

district_boundary = district_32650.dissolve()

bus_buffer = bus_32650.buffer(300)
metro_buffer = metro_32650.buffer(800)

bus_dissolved = bus_buffer.dissolve()
metro_dissolved = metro_buffer.dissolve()

bus_only_geom = bus_dissolved.difference(metro_dissolved).clip(district_boundary)
metro_only_geom = metro_dissolved.difference(bus_dissolved).clip(district_boundary)
both_geom = bus_dissolved.clip(metro_dissolved).clip(district_boundary)
neither_geom = district_boundary.difference(bus_dissolved.concat(metro_dissolved))

bus_only_geom = bus_only_geom.set_property('category', 'bus_only')
metro_only_geom = metro_only_geom.set_property('category', 'metro_only')
both_geom = both_geom.set_property('category', 'both')
neither_geom = neither_geom.set_property('category', 'neither')

regions = bus_only_geom.concat(metro_only_geom).concat(both_geom).concat(neither_geom)

regions = regions.measure('area_m2', 'area')

district_union = district_boundary.measure('district_area', 'area')

regions = regions.join(district_union, [], ['district_area'])

regions = regions.calculate('district_ratio', 'divide', 'area_m2', 'district_area')

regions = regions.complete('category', ['bus_only', 'metro_only', 'both', 'neither'], ['area_m2', 'district_ratio'])

result = regions.select_properties('category', 'area_m2', 'district_ratio')