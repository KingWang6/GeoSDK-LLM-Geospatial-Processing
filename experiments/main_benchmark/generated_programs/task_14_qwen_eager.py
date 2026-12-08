img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')

delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
masked_delta = mask_raster(delta_ndvi, mask_pair)
target = compare_raster(masked_delta, scalar=-0.15, predicate='le')

components = raster_components(target, masked_delta, band='NDVI_nov', min_cells=20)
components = rename_vector_fields(components, old=['mean_value'], new=['mean_delta_ndvi'])
result = select_fields(components, names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi'])