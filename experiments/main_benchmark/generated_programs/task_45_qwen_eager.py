north = read_vector('north_roads')
south = read_vector('south_roads')

north = vector_measure(north, field='length_m', metric='length')

nearest = vector_nearest(north, south, k=1, id_field='source_id', prefix='nearest')

result = select_fields(nearest, names=['source_id', 'length_m', 'nearest_id', 'nearest_distance'])