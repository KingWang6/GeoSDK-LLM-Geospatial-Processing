district = read_vector('district')
bus_routes = read_vector('bus_routes')
metro = read_vector('metro')

# Reproject all to EPSG:32650 for accurate metric calculations
district_proj = reproject_vector(district, crs='EPSG:32650')
bus_routes_proj = reproject_vector(bus_routes, crs='EPSG:32650')
metro_proj = reproject_vector(metro, crs='EPSG:32650')

# Clip bus routes to district boundary
clipped = clip_vector(bus_routes_proj, district_proj)

# Measure inside length in meters
clipped = vector_measure(clipped, field='inside_length_m', metric='length')

# Remove routes with no portion inside the district
clipped = vector_filter(clipped, field='inside_length_m', predicate='gt', value=0)

# Count distinct metro stations within 400m of each clipped route
clipped = vector_spatial_count(clipped, metro_proj, field='near_metro_count', distance=400, unique_by='source_id')

# Keep only required fields
result = select_fields(clipped, names=['source_id', 'inside_length_m', 'near_metro_count'])