def ndvi_and_valid(image):
    b4 = select_bands(image, names=['B4'])
    b8 = select_bands(image, names=['B8'])
    num = subtract_rasters(b8, b4)
    den = add_rasters(b8, b4)
    abs_den = absolute_raster(den)
    valid = compare_raster(abs_den, scalar=1e-6, predicate='gt')
    ndvi = divide_rasters(num, den)
    ndvi_valid = mask_raster(ndvi, valid)
    return ndvi_valid, valid

may_img = read_raster('img_may')
nov_img = read_raster('img_nov')
mask_img = read_raster('mask_pair')

may_ndvi, may_valid = ndvi_and_valid(may_img)
nov_ndvi, nov_valid = ndvi_and_valid(nov_img)

may_ndvi = rename_bands(may_ndvi, names=['may_ndvi'])
nov_ndvi = rename_bands(nov_ndvi, names=['nov_ndvi'])

delta = subtract_rasters(nov_ndvi, may_ndvi)
delta = rename_bands(delta, names=['delta_ndvi'])

mask_valid = compare_raster(mask_img, scalar=1, predicate='eq')
pair_mask = multiply_rasters(may_valid, nov_valid)
pair_mask = multiply_rasters(pair_mask, mask_valid)

may_final = mask_raster(may_ndvi, pair_mask)
nov_final = mask_raster(nov_ndvi, pair_mask)
delta_final = mask_raster(delta, pair_mask)

stacked = raster_stack(may_final, nov_final)
stacked = raster_stack(stacked, delta_final)

aoi = read_vector('aoi_nj')
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_utm, columns=4, rows=4, field='grid_id')

may_stats = zonal_statistics_centers(stacked, grid, band='may_ndvi', statistics=['count', 'mean'], prefix='may')
nov_stats = zonal_statistics_centers(stacked, grid, band='nov_ndvi', statistics=['mean'], prefix='nov')
delta_stats = zonal_statistics_centers(stacked, grid, band='delta_ndvi', statistics=['mean'], prefix='delta')

joined = vector_join(may_stats, nov_stats, on=['grid_id'], fields=['nov_mean'])
joined = vector_join(joined, delta_stats, on=['grid_id'], fields=['delta_mean'])
joined = rename_vector_fields(joined, old=['may_count'], new=['n_pair'])

result = select_fields(joined, names=['grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean'])