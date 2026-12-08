aoi = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

aoi_utm = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_utm, columns=4, rows=4, field='grid_id')

ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')

valid_may = compare_raster(ndvi_may, scalar=-9999.0, predicate='ge')
valid_nov = compare_raster(ndvi_nov, scalar=-9999.0, predicate='ge')
mask_ok = compare_raster(mask_pair, scalar=1, predicate='eq')

pair_condition = multiply_rasters(valid_may, valid_nov)
pair_condition = multiply_rasters(pair_condition, mask_ok)

paired_may = mask_raster(ndvi_may, pair_condition)
paired_nov = mask_raster(ndvi_nov, pair_condition)

may_stats = zonal_statistics_centers(
    paired_may,
    grid,
    band='NDVI_may',
    statistics=['count', 'mean'],
    prefix='may'
)

nov_stats = zonal_statistics_centers(
    paired_nov,
    grid,
    band='NDVI_nov',
    statistics=['count', 'mean'],
    prefix='nov'
)

joined = vector_join(
    may_stats,
    nov_stats,
    on=['grid_id'],
    fields=['nov_count', 'nov_mean']
)

with_delta = vector_calculate(
    joined,
    field='delta_mean',
    operation='subtract',
    left='nov_mean',
    right='may_mean'
)

renamed = rename_vector_fields(with_delta, old=['may_count'], new=['n_pair'])

result = select_fields(
    renamed,
    names=['grid_id', 'n_pair', 'may_mean', 'nov_mean', 'delta_mean']
)