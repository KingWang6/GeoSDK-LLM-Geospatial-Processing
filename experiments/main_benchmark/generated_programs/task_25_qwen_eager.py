# Read inputs
reach15 = read_vector('reach15')
reach30 = read_vector('reach30')
reach45 = read_vector('reach45')
bus_routes = read_vector('bus_routes')

# Reproject to EPSG:32650
reach15 = reproject_vector(reach15, crs='EPSG:32650')
reach30 = reproject_vector(reach30, crs='EPSG:32650')
reach45 = reproject_vector(reach45, crs='EPSG:32650')
bus_routes = reproject_vector(bus_routes, crs='EPSG:32650')

# Dissolve each reach to get single polygon per time period
A15 = vector_dissolve(reach15)
A30 = vector_dissolve(reach30)
A45 = vector_dissolve(reach45)

# Compute A15 ∪ A30 for the A45 exclusive zone
A15_A30 = vector_concat(A15, A30)
A15_A30 = vector_dissolve(A15_A30)

# Define mutually exclusive zones
Zone15 = A15
Zone30 = vector_difference(A30, A15)
Zone45 = vector_difference(A45, A15_A30)

# Clip bus routes to each exclusive zone
clipped15 = clip_vector(bus_routes, Zone15)
clipped30 = clip_vector(bus_routes, Zone30)
clipped45 = clip_vector(bus_routes, Zone45)

# Measure length of clipped geometries
clipped15 = vector_measure(clipped15, field='inside_length_m', metric='length')
clipped30 = vector_measure(clipped30, field='inside_length_m', metric='length')
clipped45 = vector_measure(clipped45, field='inside_length_m', metric='length')

# Filter only where intersection length > 0
clipped15 = vector_filter(clipped15, field='inside_length_m', predicate='gt', value=0)
clipped30 = vector_filter(clipped30, field='inside_length_m', predicate='gt', value=0)
clipped45 = vector_filter(clipped45, field='inside_length_m', predicate='gt', value=0)

# Add band_id
clipped15 = vector_set_property(clipped15, field='band_id', value=15)
clipped30 = vector_set_property(clipped30, field='band_id', value=30)
clipped45 = vector_set_property(clipped45, field='band_id', value=45)

# Concatenate all results
result = vector_concat(clipped15, clipped30)
result = vector_concat(result, clipped45)

# Select only required fields
result = select_fields(result, names=['band_id', 'source_id', 'inside_length_m'])