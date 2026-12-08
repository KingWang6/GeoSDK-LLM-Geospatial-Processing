bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

routes_proj = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_proj = reproject_vector(aoi_nj, crs='EPSG:32650')

lines_clipped = clip_vector(routes_proj, aoi_proj)
lines_len = vector_measure(lines_clipped, field='len_m', metric='length')
lines_nonzero = vector_filter(lines_len, field='len_m', predicate='gt', value=0.0)
source_lines = vector_dissolve(lines_nonzero, by=['source_id'])

buffers_raw = buffer_vector(source_lines, distance=50.0)
buffers = clip_vector(buffers_raw, aoi_proj)

def calculate_ndvi(image, name):
    b8 = select_bands(image, names=['B8'])
    b4 = select_bands(image, names=['B4'])
    numerator = subtract_rasters(b8, b4)
    denominator = add_rasters(b8, b4)
    abs_denominator = absolute_raster(denominator)
    denominator_ok = compare_raster(abs_denominator, scalar=1e-6, predicate='gt')
    raw_ndvi = divide_rasters(numerator, denominator)
    ndvi = mask_raster(raw_ndvi, denominator_ok)
    ndvi = rename_bands(ndvi, names=[name])
    return ndvi

ndvi_may = calculate_ndvi(img_may, 'NDVI_may')
ndvi_nov = calculate_ndvi(img_nov, 'NDVI_nov')

delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

pair_mask_band = select_bands(mask_pair, names=['both_dates_valid_1'])
pair_mask_band = rename_bands(pair_mask_band, names=['pair_mask'])
pair_mask_ok = compare_raster(pair_mask_band, scalar=1, predicate='eq')

delta_pair = mask_raster(delta_ndvi, pair_mask_ok)
delta_pair = rename_bands(delta_pair, names=['delta_ndvi'])

pair_valid = multiply_rasters(delta_pair, scalar=0.0)
pair_valid = add_rasters(pair_valid, scalar=1.0)
pair_valid = rename_bands(pair_valid, names=['pair_valid'])

decrease = compare_raster(delta_pair, scalar=-0.2, predicate='le')
decrease_only = mask_raster(decrease, decrease)
decrease_only = rename_bands(decrease_only, names=['decrease_only'])

pair_stats = zonal_statistics_centers(
    pair_valid,
    buffers,
    band='pair_valid',
    statistics=['count'],
    prefix='pair'
)

decrease_stats = zonal_statistics_centers(
    decrease_only,
    buffers,
    band='decrease_only',
    statistics=['count'],
    prefix='dec'
)

joined = vector_join(source_lines, pair_stats, on=['source_id'], fields=['pair_count'])
joined = vector_join(joined, decrease_stats, on=['source_id'], fields=['dec_count'])
joined = rename_vector_fields(joined, old=['pair_count', 'dec_count'], new=['n_pair', 'n_decrease'])
joined = vector_calculate(
    joined,
    field='decrease_ratio',
    operation='divide',
    left='n_decrease',
    right='n_pair'
)

result = select_fields(joined, names=['source_id', 'n_pair', 'n_decrease', 'decrease_ratio'])