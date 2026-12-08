campus = read_vector('campus')
sports = read_vector('sports')
green = read_vector('green')

campus_32650 = reproject_vector(campus, crs='EPSG:32650')
sports_32650 = reproject_vector(sports, crs='EPSG:32650')
green_32650 = reproject_vector(green, crs='EPSG:32650')

grid = vector_grid(campus_32650, columns=2, rows=2, field='grid_id')
grid_campus = clip_vector(grid, campus_32650)

grid_campus = vector_measure(grid_campus, field='campus_area_m2', metric='area')
grid_campus = vector_overlap_area(grid_campus, sports_32650, field='sport_area_m2')
grid_campus = vector_overlap_area(grid_campus, green_32650, field='green_area_m2')

result = select_fields(
    grid_campus,
    names=['grid_id', 'campus_area_m2', 'sport_area_m2', 'green_area_m2']
)