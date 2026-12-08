def compute_ndvi(b4, b8, name):
    num = subtract_rasters(b8, b4)
    den = add_rasters(b8, b4)
    ndvi = divide_rasters(num, den)
    abs_den = absolute_raster(den)
    valid = compare_raster(abs_den, scalar=1e-6, predicate='gt')
    ndvi_masked = mask_raster(ndvi, valid)
    return rename_bands(ndvi_masked, names=[name])


# Load inputs
aoi = read_vector('aoi_nj')
routes = read_vector('bus_routes')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject to EPSG:32650 for distance/area operations
aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
routes_32650 = reproject_vector(routes, crs='EPSG:32650')

# Clip routes to AOI and keep non-zero-length features
routes_clip = clip_vector(routes_32650, aoi_32650)
routes_clip = vector_measure(routes_clip, field='length_m', metric='length')
routes_nonzero = vector_filter(routes_clip, field='length_m', predicate='gt', value=0)

# One line geometry per source route inside the AOI
routes_dissolved = vector_dissolve(routes_nonzero, by=['source_id'])

# Build 50 m buffer zones per source route, clipped to AOI
zones_buf = buffer_vector(routes_dissolved, distance=50)
zones = clip_vector(zones_buf, aoi_32650)

# NDVI for each date, masked where denominator is too small
ndvi_may = compute_ndvi(
    select_bands(img_may, names=['B4']),
    select_bands(img_may, names=['B8']),
    'ndvi'
)
ndvi_nov = compute_ndvi(
    select_bands(img_nov, names=['B4']),
    select_bands(img_nov, names=['B8']),
    'ndvi'
)

# Pair-valid mask (mask_pair == 1)
pair_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
pair_valid = rename_bands(pair_valid, names=['pair_valid'])

# Restrict NDVI to pair-valid pixels and compute Nov - May delta
ndvi_may_pair = mask_raster(ndvi_may, pair_valid)
ndvi_nov_pair = mask_raster(ndvi_nov, pair_valid)
delta = subtract_rasters(ndvi_nov_pair, ndvi_may_pair)
delta = rename_bands(delta, names=['delta'])

# Decrease mask: delta <= -0.2
decrease = compare_raster(delta, scalar=-0.2, predicate='le')
decrease = rename_bands(decrease, names=['decrease'])

# Count rasters: 1 where condition holds, masked elsewhere
pair_count_raster = mask_raster(pair_valid, pair_valid)
decrease_count_raster = mask_raster(decrease, decrease)

# Zonal counts over the 50 m buffer zones
stats_pair = zonal_statistics(
    pair_count_raster, zones,
    band='pair_valid', statistics=['count'], prefix='pair'
)
stats_decrease = zonal_statistics(
    decrease_count_raster, zones,
    band='decrease', statistics=['count'], prefix='dec'
)

# Prepare stat tables for joining
stats_pair = rename_vector_fields(stats_pair, old=['pair_count'], new=['n_pair'])
stats_pair = select_fields(stats_pair, names=['source_id', 'n_pair'])
stats_decrease = rename_vector_fields(stats_decrease, old=['dec_count'], new=['n_decrease'])
stats_decrease = select_fields(stats_decrease, names=['source_id', 'n_decrease'])

# Attach counts to the original inside-line geometry
result = vector_join(routes_dissolved, stats_pair, on=['source_id'], fields=['n_pair'])
result = vector_join(result, stats_decrease, on=['source_id'], fields=['n_decrease'])

# Compute decrease ratio
result = vector_calculate(
    result, field='decrease_ratio',
    operation='divide', left='n_decrease', right='n_pair'
)

# Keep only required fields
result = select_fields(result, names=['source_id', 'n_pair', 'n_decrease', 'decrease_ratio'])

result = outputs(names=['result'], values=[result])