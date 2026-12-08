district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

district = reproject_vector(district, crs='EPSG:32650')
metro = reproject_vector(metro, crs='EPSG:32650')
bus_stops = reproject_vector(bus_stops, crs='EPSG:32650')

district = vector_spatial_count(district, metro, field='metro_records')
district = vector_spatial_count(district, bus_stops, field='bus_records')
district = vector_spatial_count(district, bus_stops, field='bus_unique_xy', unique_by='xy_id')

result = select_fields(district, names=['source_id', 'metro_records', 'bus_records', 'bus_unique_xy'])