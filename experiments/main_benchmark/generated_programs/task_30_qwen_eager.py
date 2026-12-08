# Read inputs
aoi = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject AOI to raster CRS (EPSG:32650)
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')

# Create 2x2 grid over AOI bounding box
grid = vector_grid(aoi_utm, columns=2, rows=2, field='grid_id')

# Compute NDVI for both images: (B8 - B4) / (B8 + B4)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Mask by mask_pair (keep only where both_dates_valid_1 is nonzero)
mask_band = select_bands(mask_pair, names=['both_dates_valid_1'])
ndvi_may_masked = mask_raster(ndvi_may, mask_band)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_band)

# Compute difference: nov - may
diff = rename_bands(subtract_rasters(ndvi_nov_masked, ndvi_may_masked), names=['NDVI'])

# Create binary rasters for each class
decrease = rename_bands(compare_raster(diff, scalar=-0.2, predicate='le'), names=['NDVI'])
increase = rename_bands(compare_raster(diff, scalar=0.2, predicate='ge'), names=['NDVI'])
stable = rename_bands(multiply_rasters(
    compare_raster(diff, scalar=-0.2, predicate='gt'),
    compare_raster(diff, scalar=0.2, predicate='lt')
), names=['NDVI'])

# Zonal statistics per grid cell using pixel-center coverage
stats_pair = zonal_statistics_centers(diff, grid, band='NDVI', statistics=['count'], prefix='pair')
stats_dec = zonal_statistics_centers(decrease, grid, band='NDVI', statistics=['sum'], prefix='dec')
stats_inc = zonal_statistics_centers(increase, grid, band='NDVI', statistics=['sum'], prefix='inc')
stats_stab = zonal_statistics_centers(stable, grid, band='NDVI', statistics=['sum'], prefix='stab')

# Combine results via property joins on grid_id
result = vector_join(stats_pair, stats_dec, on=['grid_id'], fields=['dec_sum'])
result = vector_join(result, stats_inc, on=['grid_id'], fields=['inc_sum'])
result = vector_join(result, stats_stab, on=['grid_id'], fields=['stab_sum'])

# Rename fields to match output specification
result = rename_vector_fields(result,
    old=['pair_count', 'dec_sum', 'stab_sum', 'inc_sum'],
    new=['n_pair', 'n_decrease', 'n_stable', 'n_increase'])

# Select only required fields (extra fields forbidden)
result = select_fields(result, names=['grid_id', 'n_pair', 'n_decrease', 'n_stable', 'n_increase'])