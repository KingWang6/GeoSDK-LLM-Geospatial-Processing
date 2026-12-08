bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')

bus_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

bus_inside = clip_vector(bus_utm, aoi_utm)
bus_inside = vector_measure(bus_inside, field='inside_length_m', metric='length')
bus_inside = vector_filter(bus_inside, field='inside_length_m', predicate='gt', value=0)

line_buffer = buffer_vector(bus_inside, distance=50)
corridor_dissolved = vector_dissolve(line_buffer, by=['source_id'])
corridor_aoi = clip_vector(corridor_dissolved, aoi_utm)
corridor_aoi = vector_measure(corridor_aoi, field='corridor_m2', metric='area')

img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')


def ndvi_from_image(image):
    b8 = select_bands(image, names=['B8'])
    b4 = select_bands(image, names=['B4'])
    numerator = subtract_rasters(b8, b4)
    denominator = add_rasters(b8, b4)
    denominator_valid = compare_raster(
        absolute_raster(denominator),
        scalar=1e-6,
        predicate='gt'
    )
    ndvi_raw = divide_rasters(numerator, denominator)
    ndvi_masked = mask_raster(ndvi_raw, denominator_valid)
    return rename_bands(ndvi_masked, names=['NDVI'])


may_ndvi = ndvi_from_image(img_may)
nov_ndvi = ndvi_from_image(img_nov)

delta = subtract_rasters(nov_ndvi, may_ndvi)
delta = rename_bands(delta, names=['delta'])

delta_valid = compare_raster(delta, other=delta, predicate='eq')
common_support = mask_raster(delta_valid, mask_pair)

may_common = mask_raster(may_ndvi, common_support)
nov_common = mask_raster(nov_ndvi, common_support)
delta_common = mask_raster(delta, common_support)

may_common = rename_bands(may_common, names=['NDVI'])
nov_common = rename_bands(nov_common, names=['NDVI'])
delta_common = rename_bands(delta_common, names=['delta'])

stats_may = zonal_statistics_centers(
    may_common,
    corridor_aoi,
    band='NDVI',
    statistics=['count', 'mean'],
    prefix='may'
)

stats_nov = zonal_statistics_centers(
    nov_common,
    corridor_aoi,
    band='NDVI',
    statistics=['count', 'mean'],
    prefix='nov'
)

stats_delta = zonal_statistics_centers(
    delta_common,
    corridor_aoi,
    band='delta',
    statistics=['count', 'mean'],
    prefix='delta'
)

stats_join = vector_join(
    stats_may,
    stats_nov,
    on=['source_id'],
    fields=['nov_count', 'nov_mean']
)

stats_join = vector_join(
    stats_join,
    stats_delta,
    on=['source_id'],
    fields=['delta_count', 'delta_mean']
)

result = vector_join(
    bus_inside,
    stats_join,
    on=['source_id'],
    fields=[
        'corridor_m2',
        'may_count',
        'may_mean',
        'nov_count',
        'nov_mean',
        'delta_count',
        'delta_mean'
    ]
)

result = rename_vector_fields(result, old=['delta_count'], new=['n_pair'])
result = select_fields(
    result,
    names=[
        'source_id',
        'inside_length_m',
        'corridor_m2',
        'n_pair',
        'may_mean',
        'nov_mean',
        'delta_mean'
    ]
)