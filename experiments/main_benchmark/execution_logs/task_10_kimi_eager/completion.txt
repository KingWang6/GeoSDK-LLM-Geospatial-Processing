campus = read_vector('campus')
roads = read_vector('campus_roads')
green = read_vector('green')

campus_32650 = reproject_vector(campus, crs='EPSG:32650')
roads_32650 = reproject_vector(roads, crs='EPSG:32650')
green_32650 = reproject_vector(green, crs='EPSG:32650')

roads_on_campus = clip_vector(roads_32650, campus_32650)
green_on_campus = clip_vector(green_32650, campus_32650)

green_buffer = buffer_vector(green_on_campus, distance=50)
green_buffer_union = vector_dissolve(green_buffer)

roads_on_campus = vector_measure(roads_on_campus, field='total_m', metric='length')

roads_near_green = clip_vector(roads_on_campus, green_buffer_union)
roads_near_green = vector_measure(roads_near_green, field='near_green_m', metric='length')

roads_joined = vector_join(
    roads_on_campus,
    roads_near_green,
    on=['source_id'],
    fields=['near_green_m']
)

roads_joined = vector_calculate(
    roads_joined,
    field='outside_m',
    operation='subtract',
    left='total_m',
    right='near_green_m'
)

roads_joined = vector_calculate(
    roads_joined,
    field='near_ratio',
    operation='divide',
    left='near_green_m',
    right='total_m'
)

roads_result = vector_filter(roads_joined, field='total_m', predicate='gt', value=0)

result = select_fields(
    roads_result,
    names=['source_id', 'total_m', 'near_green_m', 'outside_m', 'near_ratio']
)