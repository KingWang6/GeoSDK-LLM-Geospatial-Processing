img = read_raster('img_may')
mask = read_raster('mask_may')

# Calculate NDWI = (B3 - B8) / (B3 + B8)
ndwi = normalized_difference(img, 'B3', 'B8', name='NDWI')

# Apply validity mask (1=valid, 0=invalid)
ndwi_masked = mask_raster(ndwi, mask)

# Water candidates: strictly NDWI > 0.1
water = compare_raster(ndwi_masked, scalar=0.1, predicate='gt')

# Connected components (4-connected), min 5 cells, mean NDWI from values
patches = raster_components(water, ndwi_masked, band='NDWI', min_cells=5)

# Rename mean_value to mean_ndwi to match required output field
patches = rename_vector_fields(patches, old=['mean_value'], new=['mean_ndwi'])

result = patches