aoi = geo.vector('aoi_nj')
img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')

aoi_utm = aoi.reproject('EPSG:32650')
grid = aoi_utm.grid(4, 4)

may_ndvi = img_may.normalized_difference('B8', 'B4', 'ndvi')
nov_ndvi = img_nov.normalized_difference('B8', 'B4', 'ndvi')

mask_band = mask_pair.select('both_dates_valid_1')
may_masked = may_ndvi.mask(mask_band)
nov_masked = nov_ndvi.mask(mask_band)

may_valid = may_masked.compare('ge', -1e10)
nov_valid = nov_masked.compare('ge', -1e10)
both_valid = may_valid.multiply(nov_valid)

may_paired = may_masked.mask(both_valid)
nov_paired = nov_masked.mask(both_valid)

may_stats = geo.zonal_statistics_centers(may_paired, grid, 'ndvi', ['count', 'mean'], prefix='may')
nov_stats = geo.zonal_statistics_centers(nov_paired, grid, 'ndvi', ['count', 'mean'], prefix='nov')

combined = may_stats.join(nov_stats, on=['grid_id'], fields=['nov_count', 'nov_mean'])
combined = combined.calculate('delta_mean', 'subtract', 'nov_mean', 'may_mean')
combined = combined.rename_properties(['may_count'], ['n_pair'])
result = combined.select_properties('grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean')