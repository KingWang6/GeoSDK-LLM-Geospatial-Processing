green = read_vector('green')
campus = read_vector('campus')
sports = read_vector('sports')

# Reproject all to EPSG:32650 for metric calculations
green = reproject_vector(green, crs='EPSG:32650')
campus = reproject_vector(campus, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')

# Clip green to campus (intersection)
green_clipped = clip_vector(green, campus)

# Measure area of clipped green
green_clipped = vector_measure(green_clipped, field='green_area_m2', metric='area')

# Keep only those with intersection area > 0
green_clipped = vector_filter(green_clipped, field='green_area_m2', predicate='gt', value=0)

# Buffer sports by 50 m
sports_buffer = buffer_vector(sports, distance=50.0)

# Overlap area between each green and union of buffered sports
green_clipped = vector_overlap_area(green_clipped, sports_buffer, field='near_sport_area_m2')

# Nearest distance to sports polygons (unbuffered)
green_clipped = vector_nearest(green_clipped, sports, k=1, prefix='nearest_sport')

# Rename distance field to match output spec
green_clipped = rename_vector_fields(green_clipped, old=['nearest_sport_distance'], new=['nearest_sport_m'])

# Compute ratio = near_sport_area_m2 / green_area_m2
green_clipped = vector_calculate(green_clipped, field='near_ratio', operation='divide', left='near_sport_area_m2', right='green_area_m2')

# Select only required fields (geometry preserved)
result = select_fields(green_clipped, names=['source_id', 'green_area_m2', 'near_sport_area_m2', 'near_ratio', 'nearest_sport_m'])