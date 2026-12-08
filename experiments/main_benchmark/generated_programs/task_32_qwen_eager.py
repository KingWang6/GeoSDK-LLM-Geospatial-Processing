# Read inputs
bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject vectors to EPSG:32650 for raster alignment
bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_nj_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

# Clip bus routes to AOI and keep only non-zero length segments
bus_clipped = clip_vector(bus_routes_utm, aoi_nj_utm)
bus_clipped = vector_measure(bus_clipped, field='length', metric='length')
bus_clipped = vector_filter(bus_clipped, field='length', predicate='gt', value=0)

# Dissolve clipped lines by source_id for output geometry
bus_output = vector_dissolve(bus_clipped, by=['source_id'])

# Create 50m buffer zones per source_id, clipped to AOI
bus_buffered = buffer_vector(bus_clipped, distance=50.0)
bus_zones = vector_dissolve(bus_buffered, by=['source_id'])
bus_zones = clip_vector(bus_zones, aoi_nj_utm)

# Compute NDVI for both dates
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Mask NDVI with mask_pair (keep where mask_pair is nonzero, i.e. =1)
ndvi_may_masked = mask_raster(ndvi_may, mask_pair)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_pair)

# Compute delta_ndvi = NDVI_nov - NDVI_may
delta_ndvi = subtract_rasters(ndvi_nov_masked, ndvi_may_masked)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

# Create decrease mask: 1 where delta_ndvi <= -0.2, 0 otherwise, masked where invalid
decrease_mask = compare_raster(delta_ndvi, scalar=-0.2, predicate='le')

# Zonal statistics: n_pair = count of valid delta_ndvi pixels per zone
stats_pair = zonal_statistics_centers(delta_ndvi, bus_zones, band='delta_ndvi', statistics=['count'], prefix='stat')

# Zonal statistics: n_decrease = sum of decrease_mask (counts pixels where delta <= -0.2)
stats_decrease = zonal_statistics_centers(decrease_mask, bus_zones, band='delta_ndvi', statistics=['sum'], prefix='stat')

# Join statistics to output geometry
bus_result = vector_join(bus_output, stats_pair, on=['source_id'], fields=['stat_count'])
bus_result = vector_join(bus_result, stats_decrease, on=['source_id'], fields=['stat_sum'])

# Rename to required field names
bus_result = rename_vector_fields(bus_result, old=['stat_count', 'stat_sum'], new=['n_pair', 'n_decrease'])

# Calculate decrease_ratio (null if n_pair is 0)
bus_result = vector_calculate(bus_result, field='decrease_ratio', operation='divide', left='n_decrease', right='n_pair')

# Select only required fields
bus_result = select_fields(bus_result, names=['source_id', 'n_pair', 'n_decrease', 'decrease_ratio'])

result = bus_result