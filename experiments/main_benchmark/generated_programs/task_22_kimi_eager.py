# Load inputs and reproject to EPSG:32650 for metric length/area calculations
roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

roads_32650 = reproject_vector(roads, crs='EPSG:32650')
campus_32650 = reproject_vector(campus, crs='EPSG:32650')
sports_32650 = reproject_vector(sports, crs='EPSG:32650')

# Clip roads to campus and measure their total length inside campus
clipped_roads = clip_vector(roads_32650, campus_32650)
clipped_roads = vector_measure(clipped_roads, field='inside_length_m', metric='length')

# Build 100 m buffer union around all sports facilities
sports_buffer = buffer_vector(sports_32650, distance=100)

# Clip the already campus-clipped roads to the sports buffer union and measure length
near_roads = clip_vector(clipped_roads, sports_buffer)
near_roads = vector_measure(near_roads, field='near_sport_length_m', metric='length')

# Compute ratio of length near sports to total length inside campus
near_roads = vector_calculate(
    near_roads,
    field='near_ratio',
    operation='divide',
    left='near_sport_length_m',
    right='inside_length_m'
)

# Drop zero-length parts (roads that do not contribute any length inside campus)
result = vector_filter(near_roads, field='inside_length_m', predicate='gt', value=0)

# Keep only the required fields plus geometry
result = select_fields(result, names=[
    'source_id',
    'inside_length_m',
    'near_sport_length_m',
    'near_ratio'
])