campus = read_vector('campus')
green = read_vector('green')
water = read_vector('water')
bare = read_vector('bare')
sports = read_vector('sports')

campus_32650 = reproject_vector(campus, crs='EPSG:32650')
green_32650 = reproject_vector(green, crs='EPSG:32650')
water_32650 = reproject_vector(water, crs='EPSG:32650')
bare_32650 = reproject_vector(bare, crs='EPSG:32650')
sports_32650 = reproject_vector(sports, crs='EPSG:32650')

campus_diss = vector_dissolve(campus_32650)

campus_meas = vector_measure(campus_diss, field='area_m2', metric='area')
campus_area = float(campus_meas['area_m2'].iloc[0])

def build_category(collection, category):
    clipped = vector_clip(collection, campus_diss)
    dissolved = vector_dissolve(clipped)
    labeled = vector_set_property(dissolved, field='category', value=category)
    measured = vector_measure(labeled, field='area_m2', metric='area')
    ratio = vector_calculate(
        measured,
        field='campus_ratio',
        operation='divide',
        left='area_m2',
        right=campus_area
    )
    return ratio

green_out = build_category(green_32650, 'green')
water_out = build_category(water_32650, 'water')
bare_out = build_category(bare_32650, 'bare')
sports_out = build_category(sports_32650, 'sports')

union_four = vector_concat(green_out, water_out)
union_four = vector_concat(union_four, bare_out)
union_four = vector_concat(union_four, sports_out)
union_four_geom = vector_dissolve(union_four)

remaining = vector_difference(campus_diss, union_four_geom)
remaining_out = build_category(remaining, 'remaining')

result = vector_concat(green_out, water_out)
result = vector_concat(result, bare_out)
result = vector_concat(result, sports_out)
result = vector_concat(result, remaining_out)

result = select_fields(result, names=['category', 'area_m2', 'campus_ratio'])