streets = read_vector('streets')
offices = read_vector('offices')

streets = vector_measure(streets, field='length_m', metric='length')

streets = vector_nearest(streets, offices, id_field='source_id', prefix='nearest')

result = select_fields(streets, names=['source_id', 'length_m', 'nearest_id', 'nearest_distance'])