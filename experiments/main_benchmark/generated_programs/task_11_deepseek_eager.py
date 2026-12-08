campus = read_vector('campus')
sports = read_vector('sports')

campus_utm = reproject_vector(campus, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')

sports_buffer = buffer_vector(sports_utm, distance=150.0)
buffer_union = vector_dissolve(sports_buffer, by=[])
campus_union = vector_dissolve(campus_utm, by=[])

uncovered = vector_difference(campus_union, buffer_union)
uncovered_parts = vector_explode(uncovered)

uncovered_parts_sorted = sort_by_geometry(uncovered_parts)
uncovered_parts_id = vector_row_id(uncovered_parts_sorted, field='patch_id', start=1)
uncovered_parts_area = vector_measure(uncovered_parts_id, field='patch_m2', metric='area')

total_uncovered = vector_measure(uncovered, field='uncovered_total_m2', metric='area')
total_uncovered_field = select_fields(total_uncovered, names=['uncovered_total_m2'])

campus_area = vector_measure(campus_union, field='campus_m2', metric='area')
campus_area_field = select_fields(campus_area, names=['campus_m2'])

parts_total = vector_join(
    uncovered_parts_area,
    total_uncovered_field,
    on=[],
    fields=['uncovered_total_m2']
)
parts_total_campus = vector_join(
    parts_total,
    campus_area_field,
    on=[],
    fields=['campus_m2']
)

parts_covered = vector_calculate(
    parts_total_campus,
    field='covered_m2',
    operation='subtract',
    left='campus_m2',
    right='uncovered_total_m2'
)
parts_ratio = vector_calculate(
    parts_covered,
    field='covered_ratio',
    operation='divide',
    left='covered_m2',
    right='campus_m2'
)

final = select_fields(
    parts_ratio,
    names=['patch_id', 'patch_m2', 'uncovered_total_m2', 'campus_m2', 'covered_ratio']
)

result = final