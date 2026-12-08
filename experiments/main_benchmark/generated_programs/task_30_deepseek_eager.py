def make_ndvi(image):
    b8 = select_bands(image, names=['B8'])
    b4 = select_bands(image, names=['B4'])
    den = add_rasters(b8, b4)
    abs_den = absolute_raster(den)
    den_ok = compare_raster(abs_den, scalar=1e-6, predicate='gt')
    ndvi = normalized_difference(image, 'B8', 'B4', name='NDVI')
    ndvi = mask_raster(ndvi, den_ok)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi

aoi = read_vector('aoi_nj')
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_utm, columns=2, rows=2, field='grid_id')

img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

ndvi_may = make_ndvi(img_may)
ndvi_nov = make_ndvi(img_nov)

diff = subtract_rasters(ndvi_nov, ndvi_may)
diff = rename_bands(diff, names=['NDVI_diff'])

mask_ok = compare_raster(mask_pair, scalar=1, predicate='eq')
diff_masked = mask_raster(diff, mask_ok)
diff_masked = rename_bands(diff_masked, names=['NDVI_diff'])

decrease = compare_raster(diff_masked, scalar=-0.2, predicate='le')
decrease = rename_bands(decrease, names=['decrease'])

increase = compare_raster(diff_masked, scalar=0.2, predicate='ge')
increase = rename_bands(increase, names=['increase'])

gt_low = compare_raster(diff_masked, scalar=-0.2, predicate='gt')
lt_high = compare_raster(diff_masked, scalar=0.2, predicate='lt')
stable = multiply_rasters(gt_low, lt_high)
stable = rename_bands(stable, names=['stable'])

decrease_only = mask_raster(decrease, decrease)
decrease_only = rename_bands(decrease_only, names=['decrease'])

increase_only = mask_raster(increase, increase)
increase_only = rename_bands(increase_only, names=['increase'])

stable_only = mask_raster(stable, stable)
stable_only = rename_bands(stable_only, names=['stable'])

pair_stats = zonal_statistics_centers(
    diff_masked, grid, band='NDVI_diff', statistics=['count'], prefix='pair'
)
pair_stats = rename_vector_fields(pair_stats, old=['pair_count'], new=['n_pair'])

decr_stats = zonal_statistics_centers(
    decrease_only, grid, band='decrease', statistics=['count'], prefix='decr'
)
decr_stats = rename_vector_fields(decr_stats, old=['decr_count'], new=['n_decrease'])

stable_stats = zonal_statistics_centers(
    stable_only, grid, band='stable', statistics=['count'], prefix='stable'
)
stable_stats = rename_vector_fields(stable_stats, old=['stable_count'], new=['n_stable'])

inc_stats = zonal_statistics_centers(
    increase_only, grid, band='increase', statistics=['count'], prefix='inc'
)
inc_stats = rename_vector_fields(inc_stats, old=['inc_count'], new=['n_increase'])

final = vector_join(grid, pair_stats, on=['grid_id'], fields=['n_pair'])
final = vector_join(final, decr_stats, on=['grid_id'], fields=['n_decrease'])
final = vector_join(final, stable_stats, on=['grid_id'], fields=['n_stable'])
final = vector_join(final, inc_stats, on=['grid_id'], fields=['n_increase'])
final = select_fields(
    final,
    names=['grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase']
)

result = final