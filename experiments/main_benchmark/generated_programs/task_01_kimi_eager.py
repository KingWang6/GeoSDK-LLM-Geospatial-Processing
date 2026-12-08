district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

district_32650 = reproject_vector(district, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
bus_32650 = reproject_vector(bus_stops, crs='EPSG:32650')

district_counts = vector_spatial_count(district_32650, metro_32650, field='metro_records')
district_counts = vector_spatial_count(district_counts, bus_32650, field='bus_records')
district_counts = vector_spatial_count(district_counts, bus_32650, field='bus_unique_xy', unique_by='xy_id')

result = select_fields(district_counts, names=['source_id', 'metro_records', 'bus_records', 'bus_unique_xy'])