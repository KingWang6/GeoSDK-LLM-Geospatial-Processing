# Read inputs
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Compute NDWI for both periods: (B3 - B8) / (B3 + B8)
ndwi_may = normalized_difference(img_may, 'B3', 'B8', name='NDWI')
ndwi_nov = normalized_difference(img_nov, 'B3', 'B8', name='NDWI')

# Apply common validity mask (mask_pair: 1=valid, 0=invalid)
ndwi_may_masked = mask_raster(ndwi_may, mask_pair)
ndwi_nov_masked = mask_raster(ndwi_nov, mask_pair)

# Water candidates: NDWI > 0.1
water_may = compare_raster(ndwi_may_masked, scalar=0.1, predicate='gt')
water_nov = compare_raster(ndwi_nov_masked, scalar=0.1, predicate='gt')

# gain: Nov water AND NOT May water (nov - may > 0)
gain_diff = subtract_rasters(water_nov, water_may)
gain_mask = compare_raster(gain_diff, scalar=0, predicate='gt')

# loss: May water AND NOT Nov water (may - nov > 0)
loss_diff = subtract_rasters(water_may, water_nov)
loss_mask = compare_raster(loss_diff, scalar=0, predicate='gt')

# persistent: both periods water (may * nov = 1)
persistent_mask = multiply_rasters(water_may, water_nov)

# Build combined raster with codes: 1=gain, 2=loss, 3=persistent
gain_code = multiply_rasters(gain_mask, scalar=1)
loss_code = multiply_rasters(loss_mask, scalar=2)
persistent_code = multiply_rasters(persistent_mask, scalar=3)

combined = add_rasters(gain_code, loss_code)
combined = add_rasters(combined, persistent_code)

# Mask out code-0 cells (neither period water), keep only 1/2/3
combined_masked = mask_raster(combined, combined)

# Polygonize: dissolves all shapes per code into one (possibly multi-part) polygon
poly = polygonize_raster(combined_masked, band='NDWI')

# Ensure all three categories exist even if empty
poly = vector_complete(poly, field='code', values=[1, 2, 3], zero_fields=['pixel_count', 'area'])

# Assign category labels per code
gain_rows = vector_filter(poly, field='code', predicate='eq', value=1)
gain_rows = vector_set_property(gain_rows, field='category', value='gain')

loss_rows = vector_filter(poly, field='code', predicate='eq', value=2)
loss_rows = vector_set_property(loss_rows, field='category', value='loss')

persistent_rows = vector_filter(poly, field='code', predicate='eq', value=3)
persistent_rows = vector_set_property(persistent_rows, field='category', value='persistent')

# Concatenate all categories
result = vector_concat(gain_rows, loss_rows)
result = vector_concat(result, persistent_rows)

# Rename area (already pixel_count × 100 m² from affine determinant) to area_m2
result = rename_vector_fields(result, old=['area'], new=['area_m2'])

# Keep only required fields
result = select_fields(result, names=['category', 'pixel_count', 'area_m2'])