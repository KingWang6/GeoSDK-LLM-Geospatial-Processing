campus_roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

campus_roads_utm = reproject_vector(campus_roads, crs='EPSG:32650')
campus_utm = reproject_vector(campus, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')

samples = vector_sample_lines(
    campus_roads_utm,
    campus_utm,
    distance=25,
    id_field='source_id'
)

nearest = vector_nearest(
    samples,
    sports_utm,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='sport',
    connections=False
)

nearest = rename_vector_fields(
    nearest,
    old=['sport_distance'],
    new=['distance_m']
)

result = select_fields(
    nearest,
    names=['source_id', 'part_id', 'chainage_m', 'sport_id', 'distance_m']
)