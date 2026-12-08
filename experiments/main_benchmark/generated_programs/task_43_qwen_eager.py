districts = read_vector('districts')
offices = read_vector('offices')

# Count offices within each district (boundary included)
counted = vector_spatial_count(districts, offices, field='office_count')

# Calculate area of each district in m² (EPSG:32651 planar units)
measured = vector_measure(counted, field='area_m2', metric='area')

# Select only the required fields
result = select_fields(measured, names=['source_id', 'area_m2', 'office_count'])