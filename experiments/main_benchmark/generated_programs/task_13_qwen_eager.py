# Load inputs
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Compute NDVI for both dates: (B8 - B4) / (B8 + B4)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')

# Compute delta NDVI = NDVI_nov - NDVI_may
delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

# Create binary conditions: NDVI >= 0.4 for each date, and mask_pair == 1
cond_may = compare_raster(ndvi_may, scalar=0.4, predicate='ge')
cond_nov = compare_raster(ndvi_nov, scalar=0.4, predicate='ge')
cond_mask = compare_raster(mask_pair, scalar=1, predicate='eq')

# Combine conditions with AND (multiply 0/1 rasters)
target = multiply_rasters(cond_may, cond_nov)
target = multiply_rasters(target, cond_mask)
target = rename_bands(target, names=['target'])

# Mask delta_ndvi to only valid mask_pair pixels for correct mean computation
delta_ndvi_masked = mask_raster(delta_ndvi, cond_mask)

# Find 4-connected components with at least 20 pixels, compute mean delta_ndvi per patch
patches = raster_components(target, delta_ndvi_masked, band='target', min_cells=20)

# Rename mean_value to mean_delta_ndvi to match required output schema
patches = rename_vector_fields(patches, old=['mean_value'], new=['mean_delta_ndvi'])

result = patches