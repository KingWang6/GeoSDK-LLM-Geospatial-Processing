campus = read_vector('campus')
green = read_vector('green')
water = read_vector('water')
bare = read_vector('bare')
sports = read_vector('sports')

# Reproject all to EPSG:32650 for area calculations
campus = reproject_vector(campus, crs='EPSG:32650')
green = reproject_vector(green, crs='EPSG:32650')
water = reproject_vector(water, crs='EPSG:32650')
bare = reproject_vector(bare, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')

# Dissolve each category to deduplicate overlapping areas within the category
green_dissolved = vector_dissolve(green)
water_dissolved = vector_dissolve(water)
bare_dissolved = vector_dissolve(bare)
sports_dissolved = vector_dissolve(sports)

# Clip each dissolved category to campus boundary
green_clipped = clip_vector(green_dissolved, campus)
water_clipped = clip_vector(water_dissolved, campus)
bare_clipped = clip_vector(bare_dissolved, campus)
sports_clipped = clip_vector(sports_dissolved, campus)

# Measure areas in EPSG:32650
green_clipped = vector_measure(green_clipped, field='area_m2', metric='area')
water_clipped = vector_measure(water_clipped, field='area_m2', metric='area')
bare_clipped = vector_measure(bare_clipped, field='area_m2', metric='area')
sports_clipped = vector_measure(sports_clipped, field='area_m2', metric='area')

# Campus total area
campus_measured = vector_measure(campus, field='campus_area', metric='area')
campus_area = campus_measured['campus_area'].sum()

# Union of all four categories (deduplicated across categories)
all_four = vector_concat(
    vector_concat(
        vector_concat(green_clipped, water_clipped),
        bare_clipped
    ),
    sports_clipped
)
all_union = vector_dissolve(all_four)

# Remaining = campus minus union of all four
remaining = vector_difference(campus, all_union)
remaining = vector_measure(remaining, field='area_m2', metric='area')

# Set category and compute campus_ratio for each
green_clipped = vector_set_property(green_clipped, field='category', value='green')
green_clipped = vector_calculate(green_clipped, field='campus_ratio', operation='divide', left='area_m2', right=campus_area)

water_clipped = vector_set_property(water_clipped, field='category', value='water')
water_clipped = vector_calculate(water_clipped, field='campus_ratio', operation='divide', left='area_m2', right=campus_area)

bare_clipped = vector_set_property(bare_clipped, field='category', value='bare')
bare_clipped = vector_calculate(bare_clipped, field='campus_ratio', operation='divide', left='area_m2', right=campus_area)

sports_clipped = vector_set_property(sports_clipped, field='category', value='sports')
sports_clipped = vector_calculate(sports_clipped, field='campus_ratio', operation='divide', left='area_m2', right=campus_area)

remaining = vector_set_property(remaining, field='category', value='remaining')
remaining = vector_calculate(remaining, field='campus_ratio', operation='divide', left='area_m2', right=campus_area)

# Select only required fields (extra_fields forbidden)
green_clipped = select_fields(green_clipped, names=['category', 'area_m2', 'campus_ratio'])
water_clipped = select_fields(water_clipped, names=['category', 'area_m2', 'campus_ratio'])
bare_clipped = select_fields(bare_clipped, names=['category', 'area_m2', 'campus_ratio'])
sports_clipped = select_fields(sports_clipped, names=['category', 'area_m2', 'campus_ratio'])
remaining = select_fields(remaining, names=['category', 'area_m2', 'campus_ratio'])

# Concatenate all five categories into final output
result = vector_concat(
    vector_concat(
        vector_concat(
            vector_concat(green_clipped, water_clipped),
            bare_clipped
        ),
        sports_clipped
    ),
    remaining
)