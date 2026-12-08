metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

metro = reproject_vector(metro, crs='EPSG:32650')
bus_stops = reproject_vector(bus_stops, crs='EPSG:32650')

metro = vector_spatial_count(metro, bus_stops, field='bus500_records', distance=500)
metro = vector_spatial_count(metro, bus_stops, field='bus500_unique_xy', distance=500, unique_by='xy_id')

metro = vector_nearest(metro, bus_stops, k=1, id_field='source_id', prefix='nearest')

metro = rename_vector_fields(metro, old=['nearest_id', 'nearest_distance'], new=['nearest_bus_id', 'nearest_bus_m'])

metro = select_fields(metro, names=['source_id', 'bus500_records', 'bus500_unique_xy', 'nearest_bus_id', 'nearest_bus_m'])

result = metro