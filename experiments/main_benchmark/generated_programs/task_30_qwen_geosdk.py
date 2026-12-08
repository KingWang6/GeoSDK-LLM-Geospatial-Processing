aoi = geo.vector('aoi_nj')
img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')

ndvi_may = img_may.normalized_difference('B8', 'B4')
ndvi_nov = img_nov.normalized_difference('B8', 'B4')

diff = ndvi_nov.subtract(ndvi_may)

mask_raster = mask_pair.select('both_dates_valid_1')
diff_masked = diff.mask(mask_raster)

aoi_utm = aoi.reproject('EPSG:32650')
grid = aoi_utm.grid(2, 2)

decrease_cond = diff_masked.compare('le', -0.2)
decrease_valid = diff_masked.mask(decrease_cond)

increase_cond = diff_masked.compare('ge', 0.2)
increase_valid = diff_masked.mask(increase_cond)

stable_gt = diff_masked.compare('gt', -0.2)
stable_lt = diff_masked.compare('lt', 0.2)
stable_cond = stable_gt.mask(stable_lt)
stable_valid = diff_masked.mask(stable_cond)

total_stats = geo.zonal_statistics(diff_masked, grid, band='index', statistics=['count'], prefix='total')
dec_stats = geo.zonal_statistics(decrease_valid, grid, band='index', statistics=['count'], prefix='dec')
inc_stats = geo.zonal_statistics(increase_valid, grid, band='index', statistics=['count'], prefix='inc')
stab_stats = geo.zonal_statistics(stable_valid, grid, band='index', statistics=['count'], prefix='stab')

result = total_stats.join(dec_stats, on=['grid_id'], fields=['dec_count'])
result = result.join(inc_stats, on=['grid_id'], fields=['inc_count'])
result = result.join(stab_stats, on=['grid_id'], fields=['stab_count'])

result = result.rename_properties(['total_count', 'dec_count', 'inc_count', 'stab_count'], ['n_pair', 'n_decrease', 'n_increase', 'n_stable'])

result = result.select_properties('grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase')