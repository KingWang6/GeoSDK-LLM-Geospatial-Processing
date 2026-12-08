north_roads = read_vector('north_roads')
south_roads = read_vector('south_roads')

north_roads_with_length = vector_measure(
    north_roads,
    field='length_m',
    metric='length'
)

north_roads_nearest = vector_nearest(
    north_roads_with_length,
    south_roads,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest',
    connections=False
)

result = select_fields(
    north_roads_nearest,
    names=['source_id', 'length_m', 'nearest_id', 'nearest_distance']
)