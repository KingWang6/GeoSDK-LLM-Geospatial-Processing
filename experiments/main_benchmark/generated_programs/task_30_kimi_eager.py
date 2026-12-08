aoi = read_vector('aoi_nj')
aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_32650, columns=2, rows=2, field='grid_id')

img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

def ndvi_image(b8, b4):
    num = subtract_rasters(b8, b4)
    denom = add_rasters(b8, b4)
    denom_abs = absolute_raster(denom)
    valid_denom = compare_raster(denom_abs, scalar=1e-6, predicate='gt')
    num = mask_raster(num, valid_denom)
    denom = mask_raster(denom, valid_denom)
    ndvi = divide_rasters(num, denom)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi

b8_may = select_bands(img_may, names=['B8'])
b4_may = select_bands(img_may, names=['B4'])
b8_nov = select_bands(img_nov, names=['B8'])
b4_nov = select_bands(img_nov, names=['B4'])

ndvi_may = ndvi_image(b8_may, b4_may)
ndvi_nov = ndvi_image(b8_nov, b4_nov)

mask_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
mask_valid = rename_bands(mask_valid, names=['valid'])

ndvi_may_valid = mask_raster(ndvi_may, mask_valid)
ndvi_nov_valid = mask_raster(ndvi_nov, mask_valid)

diff = subtract_rasters(ndvi_nov_valid, ndvi_may_valid)
diff = rename_bands(diff, names=['diff'])

decrease = compare_raster(diff, scalar=-0.2, predicate='le')
decrease = rename_bands(decrease, names=['decrease'])
decrease_ones = mask_raster(decrease, decrease)

increase = compare_raster(diff, scalar=0.2, predicate='ge')
increase = rename_bands(increase, names=['increase'])
increase_ones = mask_raster(increase, increase)

stable_gt = compare_raster(diff, scalar=-0.2, predicate='gt')
stable_lt = compare_raster(diff, scalar=0.2, predicate='lt')
stable = multiply_rasters(stable_gt, stable_lt)
stable = rename_bands(stable, names=['stable'])
stable_ones = mask_raster(stable, stable)

pair_ones = mask_raster(mask_valid, mask_valid)

grid_stats = zonal_statistics_centers(pair_ones, grid, band='valid', statistics=['count'], prefix='pair')
grid_stats = zonal_statistics_centers(decrease_ones, grid_stats, band='decrease', statistics=['count'], prefix='dec')
grid_stats = zonal_statistics_centers(stable_ones, grid_stats, band='stable', statistics=['count'], prefix='stab')
grid_stats = zonal_statistics_centers(increase_ones, grid_stats, band='increase', statistics=['count'], prefix='inc')

grid_stats = rename_vector_fields(
    grid_stats,
    old=['pair_count', 'dec_count', 'stab_count', 'inc_count'],
    new=['n_pair', 'n_decrease', 'n_stable', 'n_increase']
)

grid_final = select_fields(grid_stats, names=['grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase'])

result = grid_final