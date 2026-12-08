campus = read_vector('campus')
campus_roads = read_vector('campus_roads')
green = read_vector('green')

# Reproject all to EPSG:32650
campus = reproject_vector(campus, crs='EPSG:32650')
campus_roads = reproject_vector(campus_roads, crs='EPSG:32650')
green = reproject_vector(green, crs='EPSG:32650')

# Clip roads to campus boundary
roads_in_campus = clip_vector(campus_roads, campus)

# Measure total length within campus
roads_in_campus = vector_measure(roads_in_campus, field='total_m', metric='length')

# Keep only roads with a portion inside campus
roads_in_campus = vector_filter(roads_in_campus, field='total_m', predicate='gt', value=0)

# Clip green to campus, dissolve to merge overlapping green areas
green_in_campus = clip_vector(green, campus)
green_union = vector_dissolve(green_in_campus)

# Buffer dissolved green by 50 m, then clip buffer to campus
green_buffer = buffer_vector(green_union, distance=50)
green_buffer_campus = clip_vector(green_buffer, campus)

# Clip each road to the green buffer (preserves rows/source_ids)
roads_near = clip_vector(roads_in_campus, green_buffer_campus)

# Measure near-green length
roads_near = vector_measure(roads_near, field='near_green_m', metric='length')

# Join near_green_m back to roads_in_campus
result = vector_join(roads_in_campus, roads_near, on=['source_id'], fields=['near_green_m'])

# Compute outside_m and near_ratio
result = vector_calculate(result, field='outside_m', operation='subtract', left='total_m', right='near_green_m')
result = vector_calculate(result, field='near_ratio', operation='divide', left='near_green_m', right='total_m')

# Select only required fields
result = select_fields(result, names=['source_id', 'total_m', 'near_green_m', 'outside_m', 'near_ratio'])