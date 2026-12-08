metro = read_vector('metro')
metro_utm = reproject_vector(metro, crs='EPSG:32650')

nearest = vector_nearest(
    metro_utm,
    metro_utm,
    k=3,
    id_field='source_id',
    exclude_self=True,
    prefix='nearest',
    connections=True
)

nearest = rename_vector_fields(
    nearest,
    old=['source_id', 'nearest_id', 'nearest_distance', 'nearest_rank'],
    new=['from_id', 'to_id', 'distance_m', 'rank']
)

result = select_fields(nearest, names=['from_id', 'to_id', 'rank', 'distance_m'])
result = outputs(names=['result'], values=[result])