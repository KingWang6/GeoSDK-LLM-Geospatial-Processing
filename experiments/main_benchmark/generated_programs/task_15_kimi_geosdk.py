may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

ndwi_may = may.normalized_difference('B3', 'B8', 'ndwi')
ndwi_nov = nov.normalized_difference('B3', 'B8', 'ndwi')

b3_may = may.select('B3')
b8_may = may.select('B8')
denom_may = b3_may.add(b8_may)
valid_denom_may = denom_may.abs().compare('gt', 1e-6)

b3_nov = nov.select('B3')
b8_nov = nov.select('B8')
denom_nov = b3_nov.add(b8_nov)
valid_denom_nov = denom_nov.abs().compare('gt', 1e-6)

pair_mask = mask.select('both_dates_valid_1').compare('eq', 1)

ndwi_may_valid = ndwi_may.mask(valid_denom_may).mask(pair_mask)
ndwi_nov_valid = ndwi_nov.mask(valid_denom_nov).mask(pair_mask)

cond_may = ndwi_may_valid.compare('le', 0.1)
cond_nov = ndwi_nov_valid.compare('gt', 0.1)
target = cond_may.multiply(cond_nov)
target_label = target.rename('label')

delta = ndwi_nov_valid.subtract(ndwi_may_valid)
delta = delta.rename('delta_ndwi')

patches = target_label.components(band='label', min_cells=8, values=delta)
patches = patches.rename_properties(['mean_value'], ['mean_delta_ndwi'])
result = patches.select_properties('patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndwi')