img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# NDVI for each date
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Denominator masks: |B8 + B4| > 1e-6
b8_may = select_bands(img_may, names=['B8'])
b4_may = select_bands(img_may, names=['B4'])
denom_may = add_rasters(b8_may, other=b4_may)
valid_denom_may = compare_raster(absolute_raster(denom_may), scalar=1e-6, predicate='gt')

b8_nov = select_bands(img_nov, names=['B8'])
b4_nov = select_bands(img_nov, names=['B4'])
denom_nov = add_rasters(b8_nov, other=b4_nov)
valid_denom_nov = compare_raster(absolute_raster(denom_nov), scalar=1e-6, predicate='gt')

# NDVI >= 0.4 masks
ndvi_ge_may = compare_raster(ndvi_may, scalar=0.4, predicate='ge')
ndvi_ge_nov = compare_raster(ndvi_nov, scalar=0.4, predicate='ge')

# Common valid mask
mask_valid = compare_raster(mask_pair, scalar=1, predicate='eq')

# Target pixels: both dates valid, both NDVI >= 0.4, mask_pair == 1
target_may = multiply_rasters(valid_denom_may, other=ndvi_ge_may)
target_nov = multiply_rasters(valid_denom_nov, other=ndvi_ge_nov)
target = multiply_rasters(target_may, other=target_nov)
target = multiply_rasters(target, other=mask_valid)
target = rename_bands(target, names=['target'])

# Delta NDVI (November - May), masked to target pixels
delta = subtract_rasters(ndvi_nov, other=ndvi_may)
delta = rename_bands(delta, names=['delta'])
delta_masked = mask_raster(delta, condition=target)

# Four-connected components with at least 20 cells, mean delta NDVI per patch
components = raster_components(target, values=delta_masked, band='target', min_cells=20)
components = rename_vector_fields(components, old=['mean_value'], new=['mean_delta_ndvi'])

# Keep only required fields
result = select_fields(components, names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi'])