aoi = geo.vector('aoi_nj')
aoi_32650 = aoi.reproject('EPSG:32650')
grid = aoi_32650.grid(columns=4, rows=4, field='grid_id')

may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

ndvi_may = may.normalized_difference('B8', 'B4', name='ndvi')
ndvi_nov = nov.normalized_difference('B8', 'B4', name='ndvi')

denom_may = may.select('B8').add(may.select('B4'))
denom_may_valid = denom_may.abs().compare('gt', 1e-6)
denom_nov = nov.select('B8').add(nov.select('B4'))
denom_nov_valid = denom_nov.abs().compare('gt', 1e-6)

mask_valid = mask.select('both_dates_valid_1').compare('eq', 1)

pair_valid = mask_valid.mask(denom_may_valid)
pair_valid = pair_valid.mask(denom_nov_valid)

ndvi_may_pair = ndvi_may.mask(pair_valid)
ndvi_nov_pair = ndvi_nov.mask(pair_valid)
delta = ndvi_nov_pair.subtract(ndvi_may_pair)

stats_may = geo.zonal_statistics_centers(ndvi_may_pair, grid, band='ndvi', statistics=['count', 'mean'], prefix='may')
stats_nov = geo.zonal_statistics_centers(ndvi_nov_pair, grid, band='ndvi', statistics=['mean'], prefix='nov')
stats_delta = geo.zonal_statistics_centers(delta, grid, band='ndvi', statistics=['mean'], prefix='delta')

joined = stats_may.join(stats_nov, on=['grid_id'], fields=['nov_mean'])
joined = joined.join(stats_delta, on=['grid_id'], fields=['delta_mean'])

result = joined.rename_properties(old=['may_count'], new=['n_pair'])
result = result.select_properties('grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean')