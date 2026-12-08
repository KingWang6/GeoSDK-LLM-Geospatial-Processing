may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

may_b4 = may.select('B4')
may_b8 = may.select('B8')
nov_b4 = nov.select('B4')
nov_b8 = nov.select('B8')

may_den = may_b8.add(may_b4)
nov_den = nov_b8.add(nov_b4)
may_ndvi = may_b8.subtract(may_b4).divide(may_den.mask(may_den.abs().compare('gt', 1e-6))).rename('ndvi_may')
nov_ndvi = nov_b8.subtract(nov_b4).divide(nov_den.mask(nov_den.abs().compare('gt', 1e-6))).rename('ndvi_nov')

delta = nov_ndvi.subtract(may_ndvi).rename('delta_ndvi')
mask_valid = mask.select('both_dates_valid_1').compare('eq', 1).rename('mask_valid')
delta_masked = delta.mask(mask_valid)

target = delta_masked.compare('le', -0.15).rename('target')
patches = target.components(band='target', min_cells=20, values=delta_masked)
patches = patches.rename_properties(old=['mean_value'], new=['mean_delta_ndvi'])
result = patches.select_properties('patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi')