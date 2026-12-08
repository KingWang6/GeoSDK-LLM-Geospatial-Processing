img = read_raster('img_may')
mask = read_raster('mask_may')

b3 = select_bands(img, names=['B3'])
b8 = select_bands(img, names=['B8'])

denominator = add_rasters(b3, b8)
numerator = subtract_rasters(b3, b8)
ndwi = divide_rasters(numerator, denominator)

abs_den = absolute_raster(denominator)
valid_den = compare_raster(abs_den, scalar=1e-6, predicate='gt')
ndwi_valid = mask_raster(ndwi, valid_den)

ndwi_masked = mask_raster(ndwi_valid, mask)
ndwi_masked = rename_bands(ndwi_masked, names=['NDWI'])

water = compare_raster(ndwi_masked, scalar=0.1, predicate='gt')
water = rename_bands(water, names=['water'])

components = raster_components(image=water, values=ndwi_masked, band='water', min_cells=5)

components = rename_vector_fields(components, old=['mean_value'], new=['mean_ndwi'])
components = select_fields(components, names=['patch_id', 'pixel_count', 'area_m2', 'mean_ndwi'])

result = components