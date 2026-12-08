district = geo.vector('district')
metro = geo.vector('metro')
bus = geo.vector('bus_stops')

district_32650 = district.reproject('EPSG:32650')
metro_32650 = metro.reproject('EPSG:32650')
bus_32650 = bus.reproject('EPSG:32650')

district_counts = district_32650.spatial_count(metro_32650, field='metro_records')
district_counts = district_counts.spatial_count(bus_32650, field='bus_records')
district_counts = district_counts.spatial_count(bus_32650, field='bus_unique_xy', unique_by='xy_id')

result = district_counts.select_properties('source_id', 'metro_records', 'bus_records', 'bus_unique_xy')