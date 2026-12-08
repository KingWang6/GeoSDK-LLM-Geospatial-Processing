blocks = read_vector('blocks')
parcels = read_vector('parcels')

# Keep only landuse = 1 parcels
code1_parcels = vector_filter(
    parcels,
    field='landuse',
    predicate='eq',
    value=1
)

# Measure each block's planar area in EPSG:32616 units
blocks_area = vector_measure(
    blocks,
    field='block_area_m2',
    metric='area'
)

# Count distinct landuse=1 parcels intersecting each block
result_with_count = vector_spatial_count(
    blocks_area,
    code1_parcels,
    field='code1_count',
    unique_by='source_id'
)

# Keep only the contract-required fields
result = select_fields(
    result_with_count,
    names=['source_id', 'block_area_m2', 'code1_count']
)