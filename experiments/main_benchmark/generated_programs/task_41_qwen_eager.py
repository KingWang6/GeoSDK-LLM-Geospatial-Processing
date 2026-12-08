blocks = read_vector('blocks')
parcels = read_vector('parcels')

# Filter parcels with landuse code 1
parcels_code1 = vector_filter(parcels, field='landuse', predicate='eq', value=1)

# Count intersecting code-1 parcels per block
blocks_with_count = vector_spatial_count(blocks, parcels_code1, field='code1_count')

# Calculate block area in square meters (EPSG:32616 is projected in meters)
blocks_with_area = vector_measure(blocks_with_count, field='block_area_m2', metric='area')

# Select only the required output fields
result = select_fields(blocks_with_area, names=['source_id', 'block_area_m2', 'code1_count'])