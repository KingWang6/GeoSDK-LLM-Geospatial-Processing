green = read_vector('green')
campus = read_vector('campus')
sports = read_vector('sports')

green_utm = reproject_vector(green, crs='EPSG:32650')
campus_utm = reproject_vector(campus, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')

green_clipped = clip_vector(green_utm, campus_utm)
green_clipped_area = vector_measure(green_clipped, field='green_area_m2', metric='area')
green_valid = vector_filter(green_clipped_area, field='green_area_m2', predicate='gt', value=0)

sports_buffer = buffer_vector(sports_utm, distance=50)
sports_buffer_union = vector_dissolve(sports_buffer, by=[])

green_near = vector_overlap_area(green_valid, sports_buffer_union, field='near_sport_area_m2')
green_ratio = vector_calculate(
    green_near,
    field='near_ratio',
    operation='divide',
    left='near_sport_area_m2',
    right='green_area_m2'
)

green_nearest = vector_nearest(
    green_ratio,
    sports_utm,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest'
)
green_nearest_renamed = rename_vector_fields(
    green_nearest,
    old=['nearest_distance'],
    new=['nearest_sport_m']
)

final = select_fields(
    green_nearest_renamed,
    names=[
        'source_id',
        'green_area_m2',
        'near_sport_area_m2',
        'near_ratio',
        'nearest_sport_m'
    ]
)

result = final