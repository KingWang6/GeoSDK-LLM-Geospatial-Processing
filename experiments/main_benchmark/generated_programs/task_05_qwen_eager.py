# Load inputs
district = read_vector('district')
metro = read_vector('metro')
bus_routes = read_vector('bus_routes')

# Reproject to EPSG:32650 for metric calculations
district = reproject_vector(district, crs='EPSG:32650')
metro = reproject_vector(metro, crs='EPSG:32650')
bus_routes = reproject_vector(bus_routes, crs='EPSG:32650')

# Clip bus routes to district boundary
clipped = clip_vector(bus_routes, district)

# Dissolve by source_id to merge multiple segments of the same route
dissolved = vector_dissolve(clipped, by=['source_id'])

# Measure total inside length (in meters, since CRS is UTM)
dissolved = vector_measure(dissolved, field='inside_length_m', metric='length')

# Keep only routes with non-zero length inside the district
dissolved = vector_filter(dissolved, field='inside_length_m', predicate='gt', value=0)

# Count distinct metro stations within 100 m of each route's inside geometry
# Dissolved geometry is one (possibly multipart) geometry per source_id,
# so each metro station is counted at most once per route.
dissolved = vector_spatial_count(dissolved, metro, field='near_metro_count', distance=100)

# Select only required output fields
result = select_fields(dissolved, names=['source_id', 'inside_length_m', 'near_metro_count'])