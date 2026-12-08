campus = read_vector('campus')
campus_utm = reproject_vector(campus, crs='EPSG:32650')
campus_boundary = vector_dissolve(campus_utm, by=[])

campus_area_table = vector_measure(campus_boundary, field='campus_area_m2', metric='area')
campus_area = float(campus_area_table['campus_area_m2'].iloc[0])

def make_category_layer(resource_id, category):
    source = read_vector(resource_id)
    source_utm = reproject_vector(source, crs='EPSG:32650')
    source_union = vector_dissolve(source_utm, by=[])
    clipped = clip_vector(source_union, campus_boundary)
    measured = vector_measure(clipped, field='area_m2', metric='area')
    with_category = vector_set_property(measured, field='category', value=category)
    with_ratio = vector_calculate(
        with_category,
        field='campus_ratio',
        operation='divide',
        left='area_m2',
        right=campus_area
    )
    return select_fields(with_ratio, names=['category', 'area_m2', 'campus_ratio'])

green_layer = make_category_layer('green', 'green')
water_layer = make_category_layer('water', 'water')
bare_layer = make_category_layer('bare', 'bare')
sports_layer = make_category_layer('sports', 'sports')

all_classes = vector_concat(green_layer, water_layer)
all_classes = vector_concat(all_classes, bare_layer)
all_classes = vector_concat(all_classes, sports_layer)
all_classes_union = vector_dissolve(all_classes, by=[])

remaining = vector_difference(campus_boundary, all_classes_union)
remaining_measured = vector_measure(remaining, field='area_m2', metric='area')
remaining_with_category = vector_set_property(remaining_measured, field='category', value='remaining')
remaining_with_ratio = vector_calculate(
    remaining_with_category,
    field='campus_ratio',
    operation='divide',
    left='area_m2',
    right=campus_area
)
remaining_layer = select_fields(
    remaining_with_ratio,
    names=['category', 'area_m2', 'campus_ratio']
)

result = vector_concat(green_layer, water_layer)
result = vector_concat(result, bare_layer)
result = vector_concat(result, sports_layer)
result = vector_concat(result, remaining_layer)