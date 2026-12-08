bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Work in the task-specified planar CRS
bus_32650 = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')

# Clip routes to AOI and keep only those with non-zero intersection length
bus_clipped = clip_vector(bus_32650, aoi_32650)
bus_clipped = vector_measure(bus_clipped, field='tmp_length', metric='length')
bus_filtered = vector_filter(bus_clipped, field='tmp_length', predicate='gt', value=0)
bus_lines = rename_vector_fields(bus_filtered, old=['tmp_length'], new=['inside_length_m'])

# 50 m corridor: buffer AOI-internal segments, dissolve by source_id, then intersect with AOI
bus_buffered = buffer_vector(bus_lines, distance=50)
corridors_dissolved = vector_dissolve(bus_buffered, by=['source_id'])
corridors_aoi = clip_vector(corridors_dissolved, aoi_32650)
corridors_aoi = vector_measure(corridors_aoi, field='corridor_m2', metric='area')

# NDVI on common valid support (mask_pair = both dates valid)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')
ndvi_may_masked = mask_raster(ndvi_may, mask_pair)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_pair)

# Unique band names for per-date and difference rasters
ndvi_may_renamed = rename_bands(ndvi_may_masked, names=['NDVI_may'])
ndvi_nov_renamed = rename_bands(ndvi_nov_masked, names=['NDVI_nov'])
ndvi_diff = subtract_rasters(ndvi_nov_renamed, ndvi_may_renamed)
ndvi_diff = rename_bands(ndvi_diff, names=['NDVI_diff'])

# Pixel-center zonal statistics over the dissolved corridors
stats_may = zonal_statistics_centers(ndvi_may_renamed, corridors_aoi, band='NDVI_may', statistics=['count', 'mean'], prefix='may')
stats_nov = zonal_statistics_centers(ndvi_nov_renamed, stats_may, band='NDVI_nov', statistics=['mean'], prefix='nov')
stats_diff = zonal_statistics_centers(ndvi_diff, stats_nov, band='NDVI_diff', statistics=['mean'], prefix='delta')

# Attach corridor statistics to the original AOI-internal line geometries
result = vector_join(bus_lines, stats_diff, on=['source_id'], fields=['corridor_m2', 'may_count', 'may_mean', 'nov_mean', 'delta_mean'])
result = rename_vector_fields(result, old=['may_count'], new=['n_pair'])
result = select_fields(result, names=['source_id', 'inside_length_m', 'corridor_m2', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean'])

result = outputs(names=['result'], values=[result])