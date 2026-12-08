aoi = geo.vector('aoi_nj')
aoi_utm = aoi.reproject('EPSG:32650')
grid = aoi_utm.grid(columns=4, rows=4, field='grid_id')

mask = geo.raster('mask_pair')
mask_band = mask.select('both_dates_valid_1')
mask_cond = mask_band.compare('eq', 1)

may = geo.raster('img_may')
nov = geo.raster('img_nov')
may_ndvi = may.normalized_difference('B8', 'B4', name='ndvi')
nov_ndvi = nov.normalized_difference('B8', 'B4', name='ndvi')

may_valid_cond = may_ndvi.compare('ge', -2).mask(mask_cond)
nov_valid_cond = nov_ndvi.compare('ge', -2).mask(mask_cond)
may_pair = may_ndvi.mask(nov_valid_cond).rename('ndvi')
nov_pair = nov_ndvi.mask(may_valid_cond).rename('ndvi')
delta = nov_pair.subtract(may_pair).rename('ndvi')

may_stats = geo.zonal_statistics_centers(may_pair, grid, band='ndvi', statistics=['count', 'mean'], prefix='may')
nov_stats = geo.zonal_statistics_centers(nov_pair, grid, band='ndvi', statistics=['mean'], prefix='nov')
delta_stats = geo.zonal_statistics_centers(delta, grid, band='ndvi', statistics=['mean'], prefix='delta')

combined = may_stats.rename_properties(['may_count'], ['n_pair'])
combined = combined.join(nov_stats, on=['grid_id'], fields=['nov_mean'])
combined = combined.join(delta_stats, on=['grid_id'], fields=['delta_mean'])
result = combined.select_properties('grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean')