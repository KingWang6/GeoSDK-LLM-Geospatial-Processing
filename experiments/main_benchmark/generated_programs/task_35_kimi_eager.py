# Load inputs
aoi = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_may = read_raster('mask_may')
mask_nov = read_raster('mask_nov')
mask_pair = read_raster('mask_pair')

# Reproject AOI to the working CRS and build the 3x3 grid
aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_32650, columns=3, rows=3, field='grid_id')


def compute_ndvi(image):
    """NDVI = (B8 - B4) / (B8 + B4), invalid where |denominator| <= 1e-6."""
    b8 = select_bands(image, names=['B8'])
    b4 = select_bands(image, names=['B4'])
    num = subtract_rasters(b8, other=b4)
    denom = add_rasters(b8, other=b4)
    ratio = divide_rasters(num, other=denom)
    denom_abs = absolute_raster(denom)
    denom_ok = compare_raster(denom_abs, scalar=1e-6, predicate='gt')
    ndvi = mask_raster(ratio, denom_ok)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi


def validity_mask(ndvi):
    """1 where NDVI is finite/valid, masked elsewhere."""
    return compare_raster(absolute_raster(ndvi), scalar=0, predicate='ge')


# NDVI for both dates
ndvi_may = compute_ndvi(img_may)
ndvi_nov = compute_ndvi(img_nov)

# Validity masks for the indices
valid_may = validity_mask(ndvi_may)
valid_nov = validity_mask(ndvi_nov)

# Own index-support masks: reflectance valid AND index finite
may_index_support = multiply_rasters(mask_may, valid_may)
may_index_support = rename_bands(may_index_support, names=['may_index_support'])
nov_index_support = multiply_rasters(mask_nov, valid_nov)
nov_index_support = rename_bands(nov_index_support, names=['nov_index_support'])

# Common index-support mask: both reflectance valid AND both NDVI finite
pair_index_support = multiply_rasters(
    mask_pair,
    multiply_rasters(valid_may, valid_nov)
)
pair_index_support = rename_bands(pair_index_support, names=['pair_index_support'])

# NDVI rasters restricted to the required supports
may_own_ndvi = mask_raster(ndvi_may, may_index_support)
nov_own_ndvi = mask_raster(ndvi_nov, nov_index_support)
pair_ndvi_may = mask_raster(ndvi_may, pair_index_support)
pair_ndvi_nov = mask_raster(ndvi_nov, pair_index_support)

# Zonal statistics over the grid (pixel-center coverage, all_touched=False by default)
stats_total = zonal_statistics_centers(
    mask_may, grid, band='valid_1_invalid_0',
    statistics=['count'], prefix='total'
)
stats_may_v = zonal_statistics_centers(
    mask_may, grid, band='valid_1_invalid_0',
    statistics=['sum'], prefix='may_v'
)
stats_nov_v = zonal_statistics_centers(
    mask_nov, grid, band='valid_1_invalid_0',
    statistics=['sum'], prefix='nov_v'
)
stats_pair_v = zonal_statistics_centers(
    mask_pair, grid, band='both_dates_valid_1',
    statistics=['sum'], prefix='pair_v'
)
stats_may_own = zonal_statistics_centers(
    may_own_ndvi, grid, band='NDVI',
    statistics=['mean'], prefix='may_own'
)
stats_nov_own = zonal_statistics_centers(
    nov_own_ndvi, grid, band='NDVI',
    statistics=['mean'], prefix='nov_own'
)
stats_may_pair = zonal_statistics_centers(
    pair_ndvi_may, grid, band='NDVI',
    statistics=['mean'], prefix='may_pair'
)
stats_nov_pair = zonal_statistics_centers(
    pair_ndvi_nov, grid, band='NDVI',
    statistics=['mean'], prefix='nov_pair'
)
stats_nidx = zonal_statistics_centers(
    pair_index_support, grid, band='pair_index_support',
    statistics=['sum'], prefix='idx_pair'
)

# Join all statistics back to the grid
joined = grid
joined = vector_join(joined, stats_total, on=['grid_id'], fields=['total_count'])
joined = vector_join(joined, stats_may_v, on=['grid_id'], fields=['may_v_sum'])
joined = vector_join(joined, stats_nov_v, on=['grid_id'], fields=['nov_v_sum'])
joined = vector_join(joined, stats_pair_v, on=['grid_id'], fields=['pair_v_sum'])
joined = vector_join(joined, stats_may_own, on=['grid_id'], fields=['may_own_mean'])
joined = vector_join(joined, stats_nov_own, on=['grid_id'], fields=['nov_own_mean'])
joined = vector_join(joined, stats_may_pair, on=['grid_id'], fields=['may_pair_mean'])
joined = vector_join(joined, stats_nov_pair, on=['grid_id'], fields=['nov_pair_mean'])
joined = vector_join(joined, stats_nidx, on=['grid_id'], fields=['idx_pair_sum'])

# Compute ratios and differences (November minus May)
joined = vector_calculate(
    joined, field='may_valid_ratio', operation='divide',
    left='may_v_sum', right='total_count'
)
joined = vector_calculate(
    joined, field='nov_valid_ratio', operation='divide',
    left='nov_v_sum', right='total_count'
)
joined = vector_calculate(
    joined, field='pair_valid_ratio', operation='divide',
    left='pair_v_sum', right='total_count'
)
joined = vector_calculate(
    joined, field='own_difference', operation='subtract',
    left='nov_own_mean', right='may_own_mean'
)
joined = vector_calculate(
    joined, field='paired_difference', operation='subtract',
    left='nov_pair_mean', right='may_pair_mean'
)

# Rename count fields to the required names
joined = rename_vector_fields(
    joined,
    old=['total_count', 'idx_pair_sum'],
    new=['n_total', 'n_index_pair']
)

# Keep only the required fields (geometry is preserved automatically)
result = select_fields(joined, names=[
    'grid_id',
    'n_total',
    'may_valid_ratio',
    'nov_valid_ratio',
    'pair_valid_ratio',
    'may_own_mean',
    'nov_own_mean',
    'may_pair_mean',
    'nov_pair_mean',
    'own_difference',
    'paired_difference',
    'n_index_pair'
])