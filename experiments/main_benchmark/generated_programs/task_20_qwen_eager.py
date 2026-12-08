roads = read_vector('campus_roads')
campus = read_vector('campus')
sports = read_vector('sports')

# Reproject all to EPSG:32650 for planar distance calculations
roads = reproject_vector(roads, crs='EPSG:32650')
campus = reproject_vector(campus, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')

# Clip roads to campus and sample every 25m along each traversal
points = vector_sample_lines(roads, campus, distance=25, id_field='source_id')

# Find nearest sports facility per point; ties broken by source_id
nearest = vector_nearest(points, sports, k=1, id_field='source_id', prefix='nearest')

# Rename to match output specification
nearest = rename_vector_fields(nearest, old=['nearest_id', 'nearest_distance'], new=['sport_id', 'distance_m'])

# Keep only required fields
result = select_fields(nearest, names=['source_id', 'part_id', 'chainage_m', 'sport_id', 'distance_m'])