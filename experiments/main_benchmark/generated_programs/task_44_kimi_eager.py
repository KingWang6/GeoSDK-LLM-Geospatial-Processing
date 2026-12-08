streets = read_vector('streets')
offices = read_vector('offices')

streets_with_nearest = vector_nearest(
    streets,
    offices,
    k=1,
    id_field='source_id',
    prefix='nearest',
    exclude_self=False
)

streets_with_length = vector_measure(
    streets_with_nearest,
    field='length_m',
    metric='length'
)

result = select_fields(
    streets_with_length,
    names=['source_id', 'length_m', 'nearest_id', 'nearest_distance']
)