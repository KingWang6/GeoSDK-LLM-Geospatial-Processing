campus = read_vector('campus')
sports = read_vector('sports')
green = read_vector('green')

campus_m = reproject_vector(campus, crs='EPSG:32650')
sports_m = reproject_vector(sports, crs='EPSG:32650')
green_m = reproject_vector(green, crs='EPSG:32650')

grid = vector_grid(campus_m, columns=2, rows=2, field='grid_id')

grid_campus = vector_overlap_area(grid, campus_m, field='campus_area_m2')
grid_sport = vector_overlap_area(grid_campus, sports_m, field='sport_area_m2')
grid_green = vector_overlap_area(grid_sport, green_m, field='green_area_m2')

result = select_fields(
    grid_green,
    names=['grid_id', 'campus_area_m2', 'sport_area_m2', 'green_area_m2']
)