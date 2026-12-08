img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')


def ndvi_and_valid_mask(image):
    b4 = select_bands(image, names=['B4'])
    b8 = select_bands(image, names=['B8'])
    numerator = subtract_rasters(b8, b4)
    denominator = add_rasters(b8, b4)
    abs_den = absolute_raster(denominator)
    valid_den = compare_raster(abs_den, scalar=1e-6, predicate='gt')
    valid_den = rename_bands(valid_den, names=['valid'])
    ndvi = divide_rasters(numerator, denominator)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi, valid_den


ndvi_may, valid_may = ndvi_and_valid_mask(img_may)
ndvi_nov, valid_nov = ndvi_and_valid_mask(img_nov)

pair_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
pair_valid = rename_bands(pair_valid, names=['valid'])

combined_valid = multiply_rasters(valid_may, valid_nov)
combined_valid = multiply_rasters(combined_valid, pair_valid)
combined_valid = rename_bands(combined_valid, names=['valid'])

ndvi_may_masked = mask_raster(ndvi_may, combined_valid)
ndvi_nov_masked = mask_raster(ndvi_nov, combined_valid)

delta_ndvi = subtract_rasters(ndvi_nov_masked, ndvi_may_masked)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

target = compare_raster(delta_ndvi, scalar=-0.15, predicate='le')
target = rename_bands(target, names=['target'])

delta_target = mask_raster(delta_ndvi, target)

components = raster_components(
    delta_target,
    values=delta_target,
    band='delta_ndvi',
    min_cells=20
)

components = rename_vector_fields(
    components,
    old=['mean_value'],
    new=['mean_delta_ndvi']
)

result = select_fields(
    components,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi']
)