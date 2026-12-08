img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

ndwi_may = normalized_difference(img_may, 'B3', 'B8', name='NDWI_may')
ndwi_nov = normalized_difference(img_nov, 'B3', 'B8', name='NDWI_nov')

ndwi_may_masked = mask_raster(ndwi_may, mask_pair)
ndwi_nov_masked = mask_raster(ndwi_nov, mask_pair)

cond_may = compare_raster(ndwi_may_masked, scalar=0.1, predicate='le')
cond_nov = compare_raster(ndwi_nov_masked, scalar=0.1, predicate='gt')

combined = multiply_rasters(cond_may, cond_nov)

delta_ndwi = subtract_rasters(ndwi_nov_masked, ndwi_may_masked)
delta_masked = mask_raster(delta_ndwi, combined)

patches = raster_components(combined, delta_masked, band='NDWI_may', min_cells=8)

patches = rename_vector_fields(patches, old=['mean_value'], new=['mean_delta_ndwi'])

result = patches