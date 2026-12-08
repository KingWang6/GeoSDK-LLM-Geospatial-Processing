roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

roads_utm = reproject_vector(roads, crs='EPSG:32650')
campus_utm = reproject_vector(campus, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')

# Clip roads to campus, explode into parts, remove zero-length parts.
roads_clip = clip_vector(roads_utm, campus_utm)
roads_parts = vector_explode(roads_clip)
roads_parts_measured = vector_measure(roads_parts, field='part_length_m', metric='length')
roads_parts_valid = vector_filter(
    roads_parts_measured,
    field='part_length_m',
    predicate='gt',
    value=0.0
)

# Dissolve by original source_id to one clipped-road geometry per source_id.
roads_dissolved = vector_dissolve(roads_parts_valid, by=['source_id'])
roads_inside = vector_measure(roads_dissolved, field='inside_length_m', metric='length')
roads_inside_valid = vector_filter(
    roads_inside,
    field='inside_length_m',
    predicate='gt',
    value=0.0
)

# Union of 100 m buffers around all sports facilities.
sports_buffers = buffer_vector(sports_utm, distance=100.0)
sports_buffer_union = vector_dissolve(sports_buffers, by=[])

# Length of each clipped road inside the sports-buffer union.
roads_near_clip = clip_vector(roads_inside_valid, sports_buffer_union)
roads_near = vector_measure(
    roads_near_clip,
    field='near_sport_length_m',
    metric='length'
)

joined = vector_join(
    roads_inside_valid,
    roads_near,
    on=['source_id'],
    fields=['near_sport_length_m']
)

joined_with_ratio = vector_calculate(
    joined,
    field='near_ratio',
    operation='divide',
    left='near_sport_length_m',
    right='inside_length_m'
)

final_nonzero = vector_filter(
    joined_with_ratio,
    field='inside_length_m',
    predicate='gt',
    value=0.0
)

result = select_fields(
    final_nonzero,
    names=[
        'source_id',
        'inside_length_m',
        'near_sport_length_m',
        'near_ratio'
    ]
)