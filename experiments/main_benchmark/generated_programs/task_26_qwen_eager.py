campus = read_vector('campus')
sports = read_vector('sports')
green = read_vector('green')

# Reproject to EPSG:32650 for planar area calculations
campus = reproject_vector(campus, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')
green = reproject_vector(green, crs='EPSG:32650')

# Create 2x2 grid from campus bounding box (north-to-south, west-to-east, IDs 1-4)
grid = vector_grid(campus, columns=2, rows=2, field='grid_id')

# Clip each grid cell to campus (preserves all 4 rows, empty if no intersection)
clipped = clip_vector(grid, campus)

# Measure campus area per grid cell
clipped = vector_measure(clipped, field='campus_area_m2', metric='area')

# Dissolve sports and green into single geometries for overlap calculation
sports_union = vector_dissolve(sports)
green_union = vector_dissolve(green)

# Calculate overlap area with sports union and green union
clipped = vector_overlap_area(clipped, sports_union, field='sport_area_m2')
clipped = vector_overlap_area(clipped, green_union, field='green_area_m2')

# Select only required fields
result = select_fields(clipped, names=['grid_id', 'campus_area_m2', 'sport_area_m2', 'green_area_m2'])