campus = geo.vector('campus').reproject('EPSG:32650')
sports = geo.vector('sports').reproject('EPSG:32650')
green = geo.vector('green').reproject('EPSG:32650')

grid = campus.grid(columns=2, rows=2, field='grid_id')
cells = grid.clip(campus)
cells = cells.measure(field='campus_area_m2', metric='area')
cells = cells.overlap_area(other=sports, field='sport_area_m2')
cells = cells.overlap_area(other=green, field='green_area_m2')

result = cells.select_properties('grid_id', 'campus_area_m2', 'sport_area_m2', 'green_area_m2')