green = geo.vector('green')
campus = geo.vector('campus')
sports = geo.vector('sports')

green_utm = green.reproject('EPSG:32650')
campus_utm = campus.reproject('EPSG:32650')
sports_utm = sports.reproject('EPSG:32650')

green_on_campus = green_utm.spatial_filter(zones=campus_utm, predicate='intersects')
green_clipped = green_on_campus.clip(zones=campus_utm)
green_clipped = green_clipped.measure(field='green_area_m2', metric='area')
green_clipped = green_clipped.filter(field='green_area_m2', predicate='gt', value=0)

sports_buf = sports_utm.buffer(distance=50)
green_clipped = green_clipped.overlap_area(other=sports_buf, field='near_sport_area_m2')
green_clipped = green_clipped.nearest(other=sports_utm, k=1, id_field='source_id', prefix='nearest', connections=False)
green_clipped = green_clipped.calculate(field='near_ratio', operation='divide', left='near_sport_area_m2', right='green_area_m2')
green_clipped = green_clipped.rename_properties(old=['nearest_distance'], new=['nearest_sport_m'])

result = green_clipped.select_properties('source_id', 'green_area_m2', 'near_sport_area_m2', 'near_ratio', 'nearest_sport_m')