may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

may_b4 = may.select('B4')
may_b8 = may.select('B8')
nov_b4 = nov.select('B4')
nov_b8 = nov.select('B8')
mask_band = mask.select('both_dates_valid_1')

den_may = may_b8.add(may_b4)
valid_may = den_may.abs().compare('gt', 1e-6)
m4v = may_b4.mask(valid_may)
m8v = may_b8.mask(valid_may)
ndvi_may = m8v.subtract(m4v).divide(m8v.add(m4v)).rename('ndvi')

den_nov = nov_b8.add(nov_b4)
valid_nov = den_nov.abs().compare('gt', 1e-6)
n4v = nov_b4.mask(valid_nov)
n8v = nov_b8.mask(valid_nov)
ndvi_nov = n8v.subtract(n4v).divide(n8v.add(n4v)).rename('ndvi')

diff = ndvi_nov.subtract(ndvi_may).rename('diff')

pair_mask = mask_band.compare('eq', 1)
pair_valid = pair_mask.multiply(valid_may).multiply(valid_nov).rename('pair')
pair_valid = pair_valid.mask(pair_valid).rename('pair')

decrease = diff.compare('le', -0.2).mask(pair_valid).rename('decrease')
increase = diff.compare('ge', 0.2).mask(pair_valid).rename('increase')
stable = diff.compare('gt', -0.2).multiply(diff.compare('lt', 0.2)).mask(pair_valid).rename('stable')

aoi = geo.vector('aoi_nj')
aoi_32650 = aoi.reproject('EPSG:32650')
grid = aoi_32650.grid(columns=2, rows=2, field='grid_id')
grid_clipped = grid.clip(aoi_32650)

stats_pair = geo.zonal_statistics_centers(pair_valid, grid_clipped, band='pair', statistics=['count'], prefix='pair')
stats_dec = geo.zonal_statistics_centers(decrease, grid_clipped, band='decrease', statistics=['count'], prefix='dec')
stats_stable = geo.zonal_statistics_centers(stable, grid_clipped, band='stable', statistics=['count'], prefix='stab')
stats_inc = geo.zonal_statistics_centers(increase, grid_clipped, band='increase', statistics=['count'], prefix='inc')

stats_pair = stats_pair.rename_properties(['pair_count'], ['n_pair'])
stats_dec = stats_dec.rename_properties(['dec_count'], ['n_decrease'])
stats_stable = stats_stable.rename_properties(['stab_count'], ['n_stable'])
stats_inc = stats_inc.rename_properties(['inc_count'], ['n_increase'])

joined = stats_pair.join(stats_dec, on=['grid_id'], fields=['n_decrease'])
joined = joined.join(stats_stable, on=['grid_id'], fields=['n_stable'])
joined = joined.join(stats_inc, on=['grid_id'], fields=['n_increase'])

result = joined.select_properties('grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase')