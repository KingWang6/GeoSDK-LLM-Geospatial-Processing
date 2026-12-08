campus = geo.vector('campus')
roads = geo.vector('campus_roads')
green = geo.vector('green')

campus_32650 = campus.reproject('EPSG:32650')
roads_32650 = roads.reproject('EPSG:32650')
green_32650 = green.reproject('EPSG:32650')

green_oncampus = green_32650.clip(campus_32650)
green_buffer = green_oncampus.buffer(50)
green_buffer_union = green_buffer.dissolve()

roads_oncampus = roads_32650.clip(campus_32650)
roads_oncampus = roads_oncampus.measure('total_m', 'length')
roads_oncampus = roads_oncampus.filter('total_m', 'gt', 0)

near_parts = roads_oncampus.clip(green_buffer_union)
near_parts = near_parts.measure('near_green_m', 'length')

roads_with_near = roads_oncampus.join(near_parts, on=['source_id'], fields=['near_green_m'])
roads_with_near = roads_with_near.calculate('outside_m', 'subtract', 'total_m', 'near_green_m')
roads_with_near = roads_with_near.calculate('near_ratio', 'divide', 'near_green_m', 'total_m')

result = roads_with_near.select_properties('source_id', 'total_m', 'near_green_m', 'outside_m', 'near_ratio')