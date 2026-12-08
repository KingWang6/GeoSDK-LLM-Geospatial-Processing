v0 = read_vector(resource_id='bus_routes')
v1 = read_vector(resource_id='aoi_nj')
v2 = read_raster(resource_id='dsm_nj')
v3 = reproject_vector(collection=v0, crs='EPSG:32650')
v4 = reproject_vector(collection=v1, crs='EPSG:32650')
v5 = vector_sample_lines(collection=v3, zones=v4, distance=30.0, id_field='source_id')
v6 = raster_sample(image=v2, points=v5, band='Elevation', field='height_m')
v7 = vector_lag_difference(collection=v6, field='height_m', output='delta_height_m', by=['source_id', 'part_id'], order='chainage_m')
result = v7

unused_buffer = buffer_vector(result, distance=1.0)
unused = vector_measure(unused_buffer, field='probe_area', metric='area')