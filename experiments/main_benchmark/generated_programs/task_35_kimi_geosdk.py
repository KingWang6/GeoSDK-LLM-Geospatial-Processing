aoi = geo.vector('aoi_nj')
aoi_32650 = aoi.reproject('EPSG:32650')
grid = aoi_32650.grid(columns=3, rows=3, field='grid_id')

img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_may = geo.raster('mask_may')
mask_nov = geo.raster('mask_nov')
mask_pair = geo.raster('mask_pair')

img_may_valid = img_may.mask(mask_may)
img_nov_valid = img_nov.mask(mask_nov)

ndvi_may = img_may_valid.normalized_difference('B8', 'B4', name='ndvi_may')
ndvi_nov = img_nov_valid.normalized_difference('B8', 'B4', name='ndvi_nov')

sum_may = img_may_valid.select('B4').add(img_may_valid.select('B8'))
abs_sum_may = sum_may.abs()
ndvi_valid_may = abs_sum_may.compare('gt', 1e-6)

sum_nov = img_nov_valid.select('B4').add(img_nov_valid.select('B8'))
abs_sum_nov = sum_nov.abs()
ndvi_valid_nov = abs_sum_nov.compare('gt', 1e-6)

ndvi_may_valid = ndvi_may.mask(ndvi_valid_may)
ndvi_nov_valid = ndvi_nov.mask(ndvi_valid_nov)

common_support = mask_pair.mask(ndvi_valid_may).mask(ndvi_valid_nov)

ndvi_may_pair = ndvi_may_valid.mask(common_support)
ndvi_nov_pair = ndvi_nov_valid.mask(common_support)

n_total_stats = geo.zonal_statistics_centers(mask_may, grid, band='valid_1_invalid_0', statistics=['count'], prefix='n_total')
may_valid_stats = geo.zonal_statistics_centers(mask_may, grid, band='valid_1_invalid_0', statistics=['sum'], prefix='may_valid')
nov_valid_stats = geo.zonal_statistics_centers(mask_nov, grid, band='valid_1_invalid_0', statistics=['sum'], prefix='nov_valid')
pair_valid_stats = geo.zonal_statistics_centers(mask_pair, grid, band='both_dates_valid_1', statistics=['sum'], prefix='pair_valid')
may_own_stats = geo.zonal_statistics_centers(ndvi_may_valid, grid, band='ndvi_may', statistics=['mean'], prefix='may_own')
nov_own_stats = geo.zonal_statistics_centers(ndvi_nov_valid, grid, band='ndvi_nov', statistics=['mean'], prefix='nov_own')
may_pair_stats = geo.zonal_statistics_centers(ndvi_may_pair, grid, band='ndvi_may', statistics=['mean'], prefix='may_pair')
nov_pair_stats = geo.zonal_statistics_centers(ndvi_nov_pair, grid, band='ndvi_nov', statistics=['mean'], prefix='nov_pair')
n_index_pair_stats = geo.zonal_statistics_centers(common_support, grid, band='both_dates_valid_1', statistics=['sum'], prefix='n_index_pair')

stats = n_total_stats
stats = stats.join(may_valid_stats, on=['grid_id'], fields=['may_valid_sum'])
stats = stats.join(nov_valid_stats, on=['grid_id'], fields=['nov_valid_sum'])
stats = stats.join(pair_valid_stats, on=['grid_id'], fields=['pair_valid_sum'])
stats = stats.join(may_own_stats, on=['grid_id'], fields=['may_own_mean'])
stats = stats.join(nov_own_stats, on=['grid_id'], fields=['nov_own_mean'])
stats = stats.join(may_pair_stats, on=['grid_id'], fields=['may_pair_mean'])
stats = stats.join(nov_pair_stats, on=['grid_id'], fields=['nov_pair_mean'])
stats = stats.join(n_index_pair_stats, on=['grid_id'], fields=['n_index_pair_sum'])

stats = stats.calculate('may_valid_ratio', 'divide', 'may_valid_sum', 'n_total_count')
stats = stats.calculate('nov_valid_ratio', 'divide', 'nov_valid_sum', 'n_total_count')
stats = stats.calculate('pair_valid_ratio', 'divide', 'pair_valid_sum', 'n_total_count')
stats = stats.calculate('own_difference', 'subtract', 'nov_own_mean', 'may_own_mean')
stats = stats.calculate('paired_difference', 'subtract', 'nov_pair_mean', 'may_pair_mean')

stats = stats.rename_properties(old=['n_total_count', 'n_index_pair_sum'], new=['n_total', 'n_index_pair'])

result = stats.select_properties('grid_id', 'n_total', 'may_valid_ratio', 'nov_valid_ratio', 'pair_valid_ratio', 'may_own_mean', 'nov_own_mean', 'may_pair_mean', 'nov_pair_mean', 'own_difference', 'paired_difference', 'n_index_pair')