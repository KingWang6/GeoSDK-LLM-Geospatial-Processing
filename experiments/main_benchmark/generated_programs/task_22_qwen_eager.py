roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

roads = reproject_vector(roads, crs='EPSG:32650')
campus = reproject_vector(campus, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')

roads_in_campus = clip_vector(roads, campus)
roads_in_campus = vector_measure(roads_in_campus, field='inside_length_m', metric='length')
roads_in_campus = vector_filter(roads_in_campus, field='inside_length_m', predicate='gt', value=0)

sports_buffer = buffer_vector(sports, distance=100.0)
sports_buffer_union = vector_dissolve(sports_buffer)

roads_near_sport = clip_vector(roads_in_campus, sports_buffer_union)
roads_near_sport = vector_measure(roads_near_sport, field='near_sport_length_m', metric='length')

result = vector_join(roads_in_campus, roads_near_sport, on=['source_id'], fields=['near_sport_length_m'])
result = vector_calculate(result, field='near_ratio', operation='divide', left='near_sport_length_m', right='inside_length_m')
result = select_fields(result, names=['source_id', 'inside_length_m', 'near_sport_length_m', 'near_ratio'])