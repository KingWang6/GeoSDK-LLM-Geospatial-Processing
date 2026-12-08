blocks = read_vector('blocks')
parcels = read_vector('parcels')

parcels_code1 = vector_filter(
    parcels,
    field='landuse',
    predicate='eq',
    value=1
)

blocks_with_area = vector_measure(
    blocks,
    field='block_area_m2',
    metric='area'
)

blocks_counted = vector_spatial_count(
    blocks_with_area,
    parcels_code1,
    field='code1_count',
    unique_by=None,
    distance=None
)

result = select_fields(
    blocks_counted,
    names=['source_id', 'block_area_m2', 'code1_count']
)