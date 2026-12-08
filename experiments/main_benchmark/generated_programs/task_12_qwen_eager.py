# Read inputs
campus = read_vector('campus')
sports = read_vector('sports')
green = read_vector('green')
water = read_vector('water')

# Reproject to EPSG:32650 for planar distance/area calculations
campus_proj = reproject_vector(campus, crs='EPSG:32650')
sports_proj = reproject_vector(sports, crs='EPSG:32650')
green_proj = reproject_vector(green, crs='EPSG:32650')
water_proj = reproject_vector(water, crs='EPSG:32650')

# Filter green to campus green spaces (those intersecting campus boundary)
green_campus = filter_features(green_proj, campus_proj, predicate='intersects')

# Buffer each sports facility by 50 m
sports_buffer = buffer_vector(sports_proj, distance=50)

# Deduplicated green area within 50 m buffer (union of green handles overlaps)
green_area = vector_overlap_area(sports_buffer, green_campus, field='green50_m2')

# Nearest water body (k=1; ties broken by smallest source_id per ranking rule)
nearest = vector_nearest(sports_proj, water_proj, k=1, id_field='source_id', prefix='nearest')

# Join green50_m2 onto the nearest result (which retains original sports geometry)
result = vector_join(nearest, green_area, on=['source_id'], fields=['green50_m2'])

# Rename to required output field names
result = rename_vector_fields(result, old=['nearest_id', 'nearest_distance'], new=['nearest_water_id', 'water_dist_m'])

# Keep only required fields (geometry preserved)
result = select_fields(result, names=['source_id', 'green50_m2', 'nearest_water_id', 'water_dist_m'])