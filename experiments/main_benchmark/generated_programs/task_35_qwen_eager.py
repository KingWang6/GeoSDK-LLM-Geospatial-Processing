# Read inputs
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_may = read_raster('mask_may')
mask_nov = read_raster('mask_nov')
mask_pair = read_raster('mask_pair')
aoi = read_vector('aoi_nj')

# Reproject AOI to EPSG:32650
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')

# Create 3x3 grid (3400m cells, grid_id 1-9 north-to-south, west-to-east)
grid = vector_grid(aoi_utm, columns=3, rows=3, field='grid_id')

# Compute NDVI for both dates: (B8-B4)/(B8+B4)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Validity indicators: 1 where NDVI is valid, masked where invalid
validity_may = compare_raster(ndvi_may, ndvi_may, predicate='ge')
validity_nov = compare_raster(ndvi_nov, ndvi_nov, predicate='ge')

# Pair index validity: 1 where both NDVI valid, masked otherwise
pair_index_validity = multiply_rasters(validity_may, validity_nov)

# Mask NDVI by pair validity for paired means
ndvi_may_paired = mask_raster(ndvi_may, pair_index_validity)
ndvi_nov_paired = mask_raster(ndvi_nov, pair_index_validity)

# Zonal statistics (pixel-center coverage, no all_touched)
# n_total and may reflectance valid count
stats_may = zonal_statistics_centers(mask_may, grid, band='valid_1_invalid_0',
                                     statistics=['count', 'sum'], prefix='may')
# nov reflectance valid count
stats_nov = zonal_statistics_centers(mask_nov, grid, band='valid_1_invalid_0',
                                     statistics=['sum'], prefix='nov')
# pair reflectance valid count
stats_pair = zonal_statistics_centers(mask_pair, grid, band='both_dates_valid_1',
                                      statistics=['sum'], prefix='pair')
# NDVI own means (each date's own valid support)
stats_ndvi_may = zonal_statistics_centers(ndvi_may, grid, band='NDVI',
                                          statistics=['mean'], prefix='may_own')
stats_ndvi_nov = zonal_statistics_centers(ndvi_nov, grid, band='NDVI',
                                          statistics=['mean'], prefix='nov_own')
# NDVI paired means (common index support)
stats_ndvi_may_paired = zonal_statistics_centers(ndvi_may_paired, grid, band='NDVI',
                                                 statistics=['mean'], prefix='may_pair')
stats_ndvi_nov_paired = zonal_statistics_centers(ndvi_nov_paired, grid, band='NDVI',
                                                 statistics=['mean'], prefix='nov_pair')
# n_index_pair: count of pixels where both NDVI valid
stats_pair_idx = zonal_statistics_centers(pair_index_validity, grid, band='NDVI',
                                          statistics=['count'], prefix='pair_idx')

# Join all statistics onto the grid
result = stats_may
result = vector_join(result, stats_nov, on=['grid_id'], fields=['nov_sum'])
result = vector_join(result, stats_pair, on=['grid_id'], fields=['pair_sum'])
result = vector_join(result, stats_ndvi_may, on=['grid_id'], fields=['may_own_mean'])
result = vector_join(result, stats_ndvi_nov, on=['grid_id'], fields=['nov_own_mean'])
result = vector_join(result, stats_ndvi_may_paired, on=['grid_id'], fields=['may_pair_mean'])
result = vector_join(result, stats_ndvi_nov_paired, on=['grid_id'], fields=['nov_pair_mean'])
result = vector_join(result, stats_pair_idx, on=['grid_id'], fields=['pair_idx_count'])

# Compute derived fields
result = vector_calculate(result, field='may_valid_ratio', operation='divide',
                          left='may_sum', right='may_count')
result = vector_calculate(result, field='nov_valid_ratio', operation='divide',
                          left='nov_sum', right='may_count')
result = vector_calculate(result, field='pair_valid_ratio', operation='divide',
                          left='pair_sum', right='may_count')
result = vector_calculate(result, field='own_difference', operation='subtract',
                          left='nov_own_mean', right='may_own_mean')
result = vector_calculate(result, field='paired_difference', operation='subtract',
                          left='nov_pair_mean', right='may_pair_mean')

# Rename to output field names
result = vector_rename_properties(result, old=['may_count', 'pair_idx_count'],
                                  new=['n_total', 'n_index_pair'])

# Select only required fields (geometry preserved)
result = select_fields(result, names=[
    'grid_id', 'n_total', 'may_valid_ratio', 'nov_valid_ratio', 'pair_valid_ratio',
    'may_own_mean', 'nov_own_mean', 'may_pair_mean', 'nov_pair_mean',
    'own_difference', 'paired_difference', 'n_index_pair'
])