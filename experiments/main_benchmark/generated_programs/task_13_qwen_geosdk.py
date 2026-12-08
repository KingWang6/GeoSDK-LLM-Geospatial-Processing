img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')

ndvi_may = img_may.normalized_difference('B8', 'B4', 'ndvi')
ndvi_nov = img_nov.normalized_difference('B8', 'B4', 'ndvi')

delta_ndvi = ndvi_nov.subtract(ndvi_may)

cond_may = ndvi_may.compare('ge', 0.4)
cond_nov = ndvi_nov.compare('ge', 0.4)
cond_mask = mask_pair.compare('eq', 1)

cond_combined = cond_may.multiply(cond_nov)
cond_combined = cond_combined.multiply(cond_mask)

patches = cond_combined.components('ndvi', min_cells=20, values=delta_ndvi)

patches = patches.rename_properties(['mean_value'], ['mean_delta_ndvi'])

result = patches