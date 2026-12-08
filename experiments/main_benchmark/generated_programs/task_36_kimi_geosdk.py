routes = geo.vector('bus_routes')
aoi = geo.vector('aoi_nj')
img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')

routes_32650 = routes.reproject('EPSG:32650')
aoi_32650 = aoi.reproject('EPSG:32650')

routes_in_aoi = routes_32650.spatial_filter(aoi_32650, predicate='intersects')
routes_clipped = routes_in_aoi.clip(aoi_32650)
routes_clipped = routes_clipped.measure('inside_length_m', 'length')
routes_clipped = routes_clipped.filter('inside_length_m', 'gt', 0)

buffers = routes_clipped.buffer(50)
buffers_dissolved = buffers.dissolve(by=['source_id'])
corridors = buffers_dissolved.clip(aoi_32650)
corridors = corridors.measure('corridor_m2', 'area')

b4_may = img_may.select('B4')
b8_may = img_may.select('B8')
sum_may = b4_may.add(b8_may)
diff_may = b8_may.subtract(b4_may)
ndvi_may_raw = diff_may.divide(sum_may)

b4_nov = img_nov.select('B4')
b8_nov = img_nov.select('B8')
sum_nov = b4_nov.add(b8_nov)
diff_nov = b8_nov.subtract(b4_nov)
ndvi_nov_raw = diff_nov.divide(sum_nov)

ndvi_diff_raw = ndvi_nov_raw.subtract(ndvi_may_raw)

valid_may = sum_may.abs().compare('gt', 1e-6)
valid_nov = sum_nov.abs().compare('gt', 1e-6)
common_valid = mask_pair.mask(valid_may).mask(valid_nov)

ndvi_may = ndvi_may_raw.mask(common_valid)
ndvi_nov = ndvi_nov_raw.mask(common_valid)
ndvi_diff = ndvi_diff_raw.mask(common_valid)

stacked = ndvi_may.rename('ndvi_may').stack(ndvi_nov.rename('ndvi_nov')).stack(ndvi_diff.rename('ndvi_diff'))

stats = geo.zonal_statistics_centers(stacked, corridors, band='ndvi_may', statistics=['count', 'mean'], prefix='may')
stats = geo.zonal_statistics_centers(stacked, stats, band='ndvi_nov', statistics=['mean'], prefix='nov')
stats = geo.zonal_statistics_centers(stacked, stats, band='ndvi_diff', statistics=['mean'], prefix='delta')
stats = stats.rename_properties(['may_count'], ['n_pair'])

result = routes_clipped.join(stats, on=['source_id'], fields=['corridor_m2', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean'])
result = result.select_properties('source_id', 'inside_length_m', 'corridor_m2', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean')