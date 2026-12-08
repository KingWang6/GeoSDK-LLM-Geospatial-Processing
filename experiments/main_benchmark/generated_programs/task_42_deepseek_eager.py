parcels = read_vector('parcels')
blocks = read_vector('blocks')

landuse_zero = vector_filter(parcels, field='landuse', predicate='eq', value=0)
parcels_with_area = vector_measure(landuse_zero, field='parcel_area_m2', metric='area')

nearest_blocks = vector_nearest(
    parcels_with_area,
    blocks,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest',
    connections=False,
)

result = select_fields(
    nearest_blocks,
    names=['source_id', 'parcel_area_m2', 'nearest_id', 'nearest_distance'],
)