routes = geo.vector('bus_routes')
aoi = geo.vector('aoi_nj')
routes_32650 = routes.reproject('EPSG:32650')
aoi_32650 = aoi.reproject('EPSG:32650')
routes_clip = routes_32650.clip(aoi_32650)
routes_clip = routes_clip.measure('length_m', 'length')
routes_clip = routes_clip.filter('length_m', 'gt', 0)
routes_dissolved = routes_clip.dissolve(by=['source_id'])

zones = routes_dissolved.buffer(50)
zones = zones.dissolve(by=['source_id'])
zones = zones.clip(aoi_32650)

may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

may_b4 = may.select(['B4']).rename(['b'])
may_b8 = may.select(['B8']).rename(['b'])
nov_b4 = nov.select(['B4']).rename(['b'])
nov_b8 = nov.select(['B8']).rename(['b'])

may_sum = may_b8.add(may_b4)
denom_may = may_sum.abs().compare('gt', 1e-6).rename(['valid'])
may_ndvi = may_b8.subtract(may_b4).divide(may_sum.mask(denom_may)).rename(['ndvi'])

nov_sum = nov_b8.add(nov_b4)
denom_nov = nov_sum.abs().compare('gt', 1e-6).rename(['valid'])
nov_ndvi = nov_b8.subtract(nov_b4).divide(nov_sum.mask(denom_nov)).rename(['ndvi'])

mask_valid = mask.select(['both_dates_valid_1']).compare('eq', 1).rename(['valid'])

pair_valid = denom_may.multiply(denom_nov).multiply(mask_valid)
delta = nov_ndvi.subtract(may_ndvi).mask(pair_valid)
decrease = delta.compare('le', -0.2)

pair_count = pair_valid.mask(pair_valid).rename(['pair'])
decrease_count = decrease.mask(decrease).rename(['decrease'])

stats_zones = geo.zonal_statistics_centers(pair_count, zones, band='pair', statistics=['sum'], prefix='pair')
stats_zones = geo.zonal_statistics_centers(decrease_count, stats_zones, band='decrease', statistics=['sum'], prefix='dec')

stats_table = stats_zones.select_properties(['source_id', 'pair_sum', 'dec_sum'])
result_lines = routes_dissolved.join(stats_table, on=['source_id'], fields=['pair_sum', 'dec_sum'])
result_lines = result_lines.rename_properties(old=['pair_sum', 'dec_sum'], new=['n_pair', 'n_decrease'])
result_lines = result_lines.calculate('decrease_ratio', 'divide', 'n_decrease', 'n_pair')
result = result_lines.select_properties(['source_id', 'n_pair', 'n_decrease', 'decrease_ratio'])