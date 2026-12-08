# Read inputs
aoi = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject AOI to EPSG:32650
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')

# Create 4x4 grid (north-to-south, west-to-east, IDs 1-16)
grid = vector_grid(aoi_utm, columns=4, rows=4, field='grid_id')

# Compute NDVI for both dates
may_ndvi = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
nov_ndvi = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Mask with mask_pair (keep only where mask_pair is valid and nonzero)
may_masked = mask_raster(may_ndvi, mask_pair)
nov_masked = mask_raster(nov_ndvi, mask_pair)

# Build paired mask: valid only where both may_masked and nov_masked are valid
cmp_may = compare_raster(may_masked, scalar=0, predicate='ge')
cmp_nov = compare_raster(nov_masked, scalar=0, predicate='ge')
both_valid = multiply_rasters(cmp_may, cmp_nov)
both_valid_shifted = add_rasters(both_valid, scalar=1)

# Apply paired mask to both NDVI rasters
may_paired = mask_raster(may_masked, both_valid_shifted)
nov_paired = mask_raster(nov_masked, both_valid_shifted)

# Zonal statistics per grid cell (pixel-center coverage)
may_stats = zonal_statistics_centers(may_paired, grid, band='NDVI', statistics=['count', 'mean'], prefix='may')
nov_stats = zonal_statistics_centers(nov_paired, grid, band='NDVI', statistics=['count', 'mean'], prefix='nov')

# Join nov statistics into may statistics on grid_id
combined = vector_join(may_stats, nov_stats, on=['grid_id'], fields=['nov_count', 'nov_mean'])

# Rename may_count to n_pair
combined = rename_vector_fields(combined, old=['may_count'], new=['n_pair'])

# Compute delta_mean = nov_mean - may_mean
combined = vector_calculate(combined, field='delta_mean', operation='subtract', left='nov_mean', right='may_mean')

# Select only required fields (geometry preserved automatically)
result = select_fields(combined, names=['grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean'])