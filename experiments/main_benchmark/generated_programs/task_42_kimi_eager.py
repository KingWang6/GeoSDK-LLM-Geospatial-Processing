parcels = read_vector('parcels')
blocks = read_vector('blocks')

lu0_parcels = vector_filter(parcels, field='landuse', predicate='eq', value=0)

nearest = vector_nearest(
    lu0_parcels,
    blocks,
    k=1,
    id_field='source_id',
    prefix='nearest'
)

with_area = vector_measure(nearest, field='parcel_area_m2', metric='area')

result = select_fields(
    with_area,
    names=['source_id', 'parcel_area_m2', 'nearest_id', 'nearest_distance']
)