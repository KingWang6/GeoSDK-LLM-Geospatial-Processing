campus = geo.vector('campus')
sports = geo.vector('sports')
green = geo.vector('green')
water = geo.vector('water')

campus_32650 = campus.reproject('EPSG:32650')
sports_32650 = sports.reproject('EPSG:32650')
green_32650 = green.reproject('EPSG:32650')
water_32650 = water.reproject('EPSG:32650')

green_campus = green_32650.clip(campus_32650)
water_campus = water_32650.clip(campus_32650)
green_campus = green_campus.spatial_filter(campus_32650, predicate='intersects')
water_campus = water_campus.spatial_filter(campus_32650, predicate='intersects')

sports_buf = sports_32650.buffer(50)
green_overlap = sports_buf.overlap_area(green_campus, field='green50_m2')

sports_nearest = sports_32650.nearest(water_campus, k=1, id_field='source_id', prefix='nearest')

joined = sports_nearest.join(green_overlap, on=['source_id'], fields=['green50_m2'])
renamed = joined.rename_properties(old=['nearest_id', 'nearest_distance'], new=['nearest_water_id', 'water_dist_m'])
result = renamed.select_properties('source_id', 'green50_m2', 'nearest_water_id', 'water_dist_m')