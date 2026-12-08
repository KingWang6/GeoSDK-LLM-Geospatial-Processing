parcels = read_vector('parcels')
blocks = read_vector('blocks')

# Filter parcels to only landuse=0
filtered_parcels = vector_filter(parcels, field='landuse', predicate='eq', value=0)

# Calculate parcel area in m2
filtered_parcels = vector_measure(filtered_parcels, field='parcel_area_m2', metric='area')

# Find nearest block by geometric distance; ties broken by smaller source_id
result = vector_nearest(filtered_parcels, blocks, k=1, id_field='source_id', prefix='nearest')

# Select only the required output fields
result = select_fields(result, names=['source_id', 'parcel_area_m2', 'nearest_id', 'nearest_distance'])