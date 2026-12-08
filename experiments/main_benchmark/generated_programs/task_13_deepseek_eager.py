img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

b8_may = select_bands(img_may, names=['B8'])
b4_may = select_bands(img_may, names=['B4'])
den_may = add_rasters(b8_may, b4_may)
valid_den_may = compare_raster(absolute_raster(den_may), scalar=1e-6, predicate='gt')

ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_may = mask_raster(ndvi_may, valid_den_may)

b8_nov = select_bands(img_nov, names=['B8'])
b4_nov = select_bands(img_nov, names=['B4'])
den_nov = add_rasters(b8_nov, b4_nov)
valid_den_nov = compare_raster(absolute_raster(den_nov), scalar=1e-6, predicate='gt')

ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')
ndvi_nov = mask_raster(ndvi_nov, valid_den_nov)

thr_may = compare_raster(ndvi_may, scalar=0.4, predicate='ge')
thr_nov = compare_raster(ndvi_nov, scalar=0.4, predicate='ge')
both_thr = multiply_rasters(thr_may, thr_nov)

mask_cond = compare_raster(mask_pair, scalar=1, predicate='eq')
target = mask_raster(both_thr, mask_cond)
target = rename_bands(target, names=['target'])

delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

patches = raster_components(
    target,
    values=delta_ndvi,
    band='target',
    min_cells=20
)

patches = rename_vector_fields(
    patches,
    old=['mean_value'],
    new=['mean_delta_ndvi']
)

result = select_fields(
    patches,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi']
)