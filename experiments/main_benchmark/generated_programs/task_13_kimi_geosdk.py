may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

may_ndvi = may.normalized_difference('B8', 'B4', 'ndvi')
nov_ndvi = nov.normalized_difference('B8', 'B4', 'ndvi')

may_denom = may.select('B8').add(may.select('B4'))
nov_denom = nov.select('B8').add(nov.select('B4'))
may_denom_valid = may_denom.abs().compare('gt', 0.000001)
nov_denom_valid = nov_denom.abs().compare('gt', 0.000001)

may_ndvi_valid = may_ndvi.mask(may_denom_valid)
nov_ndvi_valid = nov_ndvi.mask(nov_denom_valid)

may_high = may_ndvi_valid.compare('ge', 0.4)
nov_high = nov_ndvi_valid.compare('ge', 0.4)
mask_ok = mask.select('both_dates_valid_1').compare('eq', 1)

target = may_high.mask(nov_high).mask(mask_ok).rename('target')
delta = nov_ndvi_valid.subtract(may_ndvi_valid).mask(target).rename('delta_ndvi')

patches = target.components('target', 20, delta)
renamed = patches.rename_properties(['mean_value'], ['mean_delta_ndvi'])
result = renamed.select_properties('patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi')