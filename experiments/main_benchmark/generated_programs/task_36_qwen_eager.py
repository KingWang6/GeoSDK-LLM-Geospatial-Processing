# Read inputs
bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject vectors to EPSG:32650
bus_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

# Dissolve AOI to union polygon
aoi_union = vector_dissolve(aoi_utm)

# Filter bus routes that intersect AOI
bus_intersect = filter_features(bus_utm, aoi_union, predicate='intersects')

# Clip to AOI
bus_clipped = clip_vector(bus_intersect, aoi_union)

# Remove zero-length (empty) geometries
bus_clipped = vector_measure(bus_clipped, field='_tmp_len', metric='length')
bus_clipped = vector_filter(bus_clipped, field='_tmp_len', predicate='gt', value=0)

# Dissolve clipped lines by source_id → output line geometry
bus_lines = vector_dissolve(bus_clipped, by=['source_id'])

# Corridor: buffer → dissolve by source_id → intersect AOI
bus_buffer = buffer_vector(bus_clipped, distance=50.0)
corridor = vector_dissolve(bus_buffer, by=['source_id'])
corridor = clip_vector(corridor, aoi_union)

# Measure corridor area
corridor = vector_measure(corridor, field='corridor_m2', metric='area')

# NDVI for both periods
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')

# Mask with pair-validity mask
ndvi_may_masked = mask_raster(ndvi_may, mask_pair)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_pair)

# Build common-support validity indicator (nonzero where both NDVI valid)
ndvi_diff = subtract_rasters(ndvi_nov_masked, ndvi_may_masked)
ge_cond = compare_raster(ndvi_diff, scalar=0, predicate='ge')
lt_cond = compare_raster(ndvi_diff, scalar=0, predicate='lt')
valid_both = add_rasters(ge_cond, lt_cond)

ndvi_may_common = mask_raster(ndvi_may_masked, valid_both)
ndvi_nov_common = mask_raster(ndvi_nov_masked, valid_both)

# Zonal statistics on corridor (pixel-center, all_touched=False)
stats_may = zonal_statistics(ndvi_may_common, corridor, band='NDVI_may',
                             statistics=['count', 'mean'], prefix='may')
stats_nov = zonal_statistics(ndvi_nov_common, corridor, band='NDVI_nov',
                             statistics=['count', 'mean'], prefix='nov')

# Join statistics and corridor area to line geometry
bus_lines = vector_join(bus_lines, stats_may, on=['source_id'],
                        fields=['corridor_m2', 'may_count', 'may_mean'])
bus_lines = vector_join(bus_lines, stats_nov, on=['source_id'],
                        fields=['nov_mean'])

# Rename count → n_pair
bus_lines = rename_vector_fields(bus_lines, old=['may_count'], new=['n_pair'])

# Compute delta_mean = nov_mean − may_mean
bus_lines = vector_calculate(bus_lines, field='delta_mean',
                             operation='subtract', left='nov_mean', right='may_mean')

# Measure inside line length
bus_lines = vector_measure(bus_lines, field='inside_length_m', metric='length')

# Select only required fields (extra_fields forbidden)
result = select_fields(bus_lines, names=[
    'source_id', 'inside_length_m', 'corridor_m2',
    'n_pair', 'may_mean', 'nov_mean', 'delta_mean'
])