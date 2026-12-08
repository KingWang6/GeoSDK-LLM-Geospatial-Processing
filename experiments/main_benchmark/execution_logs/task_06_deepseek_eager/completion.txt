metro = read_vector('metro')
metro_projected = reproject_vector(metro, crs='EPSG:32650')

nearest = vector_nearest(
    metro_projected,
    metro_projected,
    k=3,
    id_field='source_id',
    exclude_self=True,
    prefix='nearest',
    connections=True
)

renamed = rename_vector_fields(
    nearest,
    old=['source_id', 'nearest_id', 'nearest_rank', 'nearest_distance'],
    new=['from_id', 'to_id', 'rank', 'distance_m']
)

result = select_fields(
    renamed,
    names=['from_id', 'to_id', 'rank', 'distance_m']
)