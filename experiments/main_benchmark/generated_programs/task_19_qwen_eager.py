dsm = read_raster('dsm_nj')
focal_max = raster_focal(dsm, statistic='max', size=7)
focal_min = raster_focal(dsm, statistic='min', size=7)
relief = subtract_rasters(focal_max, focal_min)

bus = read_vector('bus_routes')
aoi = read_vector('aoi_nj')

bus_32650 = reproject_vector(bus, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')

samples = vector_sample_lines(bus_32650, aoi_32650, distance=90, id_field='source_id')

sampled = raster_sample(relief, samples, band='Elevation', field='relief_7_m')

result = vector_lag_difference(sampled, field='relief_7_m', output='delta_relief_7_m', by=['source_id', 'part_id'], order='chainage_m')

result = select_fields(result, names=['source_id', 'part_id', 'chainage_m', 'relief_7_m', 'delta_relief_7_m'])