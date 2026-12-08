roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

roads_m = reproject_vector(roads, crs='EPSG:32650')
campus_m = reproject_vector(campus, crs='EPSG:32650')
sports_m = reproject_vector(sports, crs='EPSG:32650')

sampled = vector_sample_lines(roads_m, campus_m, distance=25, id_field='source_id')

nearest = vector_nearest(sampled, sports_m, k=1, id_field='source_id', exclude_self=False, prefix='nearest', connections=False)

renamed = rename_vector_fields(nearest, old=['nearest_id', 'nearest_distance'], new=['sport_id', 'distance_m'])

result = select_fields(renamed, names=['source_id', 'part_id', 'chainage_m', 'sport_id', 'distance_m'])