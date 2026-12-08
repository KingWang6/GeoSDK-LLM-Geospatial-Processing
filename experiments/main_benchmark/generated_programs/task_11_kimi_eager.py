campus = read_vector('campus')
sports = read_vector('sports')

campus_32650 = reproject_vector(campus, crs='EPSG:32650')
sports_32650 = reproject_vector(sports, crs='EPSG:32650')

buffers = buffer_vector(sports_32650, distance=150)
fused = vector_dissolve(buffers)
covered = clip_vector(fused, campus_32650)

uncovered = vector_difference(campus_32650, covered)
patches = vector_explode(uncovered)
patches = sort_by_geometry(patches)
patches = vector_row_id(patches, field='patch_id', start=1)
patches = vector_measure(patches, field='patch_m2', metric='area')

campus_measured = vector_measure(campus_32650, field='campus_m2', metric='area')
campus_m2 = float(campus_measured['campus_m2'].iloc[0])
uncovered_total_m2 = float(patches['patch_m2'].sum())

patches = vector_set_property(patches, field='uncovered_total_m2', value=uncovered_total_m2)
patches = vector_set_property(patches, field='campus_m2', value=campus_m2)

patches = vector_calculate(
    patches,
    field='covered_area_m2',
    operation='subtract',
    left='campus_m2',
    right='uncovered_total_m2'
)
patches = vector_calculate(
    patches,
    field='covered_ratio',
    operation='divide',
    left='covered_area_m2',
    right='campus_m2'
)

patches = select_fields(
    patches,
    names=['patch_id', 'patch_m2', 'uncovered_total_m2', 'campus_m2', 'covered_ratio']
)

result = patches