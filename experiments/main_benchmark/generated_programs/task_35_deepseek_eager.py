aoi = read_vector('aoi_nj')
aoi_proj = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_proj, columns=3, rows=3, field='grid_id')

img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_may = read_raster('mask_may')
mask_nov = read_raster('mask_nov')
mask_pair = read_raster('mask_pair')


def make_ndvi(image, valid_mask):
    b4 = select_bands(image, names=['B4'])
    b8 = select_bands(image, names=['B8'])
    b4_sum = rename_bands(b4, names=['sum'])
    b8_sum = rename_bands(b8, names=['sum'])
    denom = add_rasters(b8_sum, b4_sum)
    denom_ok = compare_raster(absolute_raster(denom), scalar=1e-6, predicate='gt')
    mask_valid = compare_raster(valid_mask, scalar=1, predicate='eq')
    ndvi_raw = normalized_difference(image, 'B8', 'B4', name='NDVI')
    ndvi = mask_raster(ndvi_raw, denom_ok)
    ndvi = mask_raster(ndvi, mask_valid)
    return ndvi


may_ndvi = make_ndvi(img_may, mask_may)
nov_ndvi = make_ndvi(img_nov, mask_nov)

may_valid_cond = compare_raster(absolute_raster(may_ndvi), scalar=0, predicate='ge')
nov_valid_cond = compare_raster(absolute_raster(nov_ndvi), scalar=0, predicate='ge')

pair_may_ndvi = mask_raster(may_ndvi, nov_valid_cond)
pair_nov_ndvi = mask_raster(nov_ndvi, may_valid_cond)

stats_total = zonal_statistics_centers(
    mask_pair, grid,
    band='both_dates_valid_1',
    statistics=['count'],
    prefix='total'
)
stats_total = rename_vector_fields(stats_total, old=['total_count'], new=['n_total'])

stats_may = zonal_statistics_centers(
    mask_may, grid,
    band='valid_1_invalid_0',
    statistics=['sum'],
    prefix='may'
)
stats_nov = zonal_statistics_centers(
    mask_nov, grid,
    band='valid_1_invalid_0',
    statistics=['sum'],
    prefix='nov'
)
stats_pair = zonal_statistics_centers(
    mask_pair, grid,
    band='both_dates_valid_1',
    statistics=['sum'],
    prefix='pair'
)

stats_may_own = zonal_statistics_centers(
    may_ndvi, grid,
    band='NDVI',
    statistics=['mean'],
    prefix='may_own'
)
stats_nov_own = zonal_statistics_centers(
    nov_ndvi, grid,
    band='NDVI',
    statistics=['mean'],
    prefix='nov_own'
)

stats_pair_may = zonal_statistics_centers(
    pair_may_ndvi, grid,
    band='NDVI',
    statistics=['count', 'mean'],
    prefix='pair'
)
stats_pair_may = rename_vector_fields(
    stats_pair_may,
    old=['pair_count', 'pair_mean'],
    new=['n_index_pair', 'may_pair_mean']
)

stats_pair_nov = zonal_statistics_centers(
    pair_nov_ndvi, grid,
    band='NDVI',
    statistics=['mean'],
    prefix='nov_pair'
)

merged = vector_join(grid, stats_total, on=['grid_id'], fields=['n_total'])
merged = vector_join(merged, stats_may, on=['grid_id'], fields=['may_sum'])
merged = vector_join(merged, stats_nov, on=['grid_id'], fields=['nov_sum'])
merged = vector_join(merged, stats_pair, on=['grid_id'], fields=['pair_sum'])
merged = vector_join(merged, stats_may_own, on=['grid_id'], fields=['may_own_mean'])
merged = vector_join(merged, stats_nov_own, on=['grid_id'], fields=['nov_own_mean'])
merged = vector_join(merged, stats_pair_may, on=['grid_id'], fields=['n_index_pair', 'may_pair_mean'])
merged = vector_join(merged, stats_pair_nov, on=['grid_id'], fields=['nov_pair_mean'])

merged = vector_calculate(
    merged,
    field='may_valid_ratio',
    operation='divide',
    left='may_sum',
    right='n_total'
)
merged = vector_calculate(
    merged,
    field='nov_valid_ratio',
    operation='divide',
    left='nov_sum',
    right='n_total'
)
merged = vector_calculate(
    merged,
    field='pair_valid_ratio',
    operation='divide',
    left='pair_sum',
    right='n_total'
)

merged = vector_calculate(
    merged,
    field='own_difference',
    operation='subtract',
    left='nov_own_mean',
    right='may_own_mean'
)
merged = vector_calculate(
    merged,
    field='paired_difference',
    operation='subtract',
    left='nov_pair_mean',
    right='may_pair_mean'
)

result = select_fields(
    merged,
    names=[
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
        'n_index_pair',
    ]
)