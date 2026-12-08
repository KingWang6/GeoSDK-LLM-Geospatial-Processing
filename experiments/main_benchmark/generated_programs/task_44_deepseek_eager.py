streets = read_vector('streets')
offices = read_vector('offices')

streets_with_length = vector_measure(streets, field='length_m', metric='length')

streets_nearest = vector_nearest(
    streets_with_length,
    offices,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest',
    connections=False,
)

result = select_fields(
    streets_nearest,
    names=['source_id', 'length_m', 'nearest_id', 'nearest_distance'],
)