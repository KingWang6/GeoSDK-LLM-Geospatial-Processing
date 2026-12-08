green = read_vector('green')
campus = read_vector('campus')
sports = read_vector('sports')

green_32650 = reproject_vector(green, crs='EPSG:32650')
campus_32650 = reproject_vector(campus, crs='EPSG:32650')
sports_32650 = reproject_vector(sports, crs='EPSG:32650')

green_campus = clip_vector(green_32650, campus_32650)
green_campus = vector_measure(green_campus, field='green_area_m2', metric='area')
green_campus = vector_filter(green_campus, field='green_area_m2', predicate='gt', value=0)

sports_buf = buffer_vector(sports_32650, distance=50)

green_campus = vector_overlap_area(green_campus, sports_buf, field='near_sport_area_m2')
green_campus = vector_nearest(green_campus, sports_32650, k=1, prefix='nearest')
green_campus = rename_vector_fields(green_campus, old=['nearest_distance'], new=['nearest_sport_m'])
green_campus = vector_calculate(
    green_campus,
    field='near_ratio',
    operation='divide',
    left='near_sport_area_m2',
    right='green_area_m2'
)

result = select_fields(
    green_campus,
    names=['source_id', 'green_area_m2', 'near_sport_area_m2', 'near_ratio', 'nearest_sport_m']
)