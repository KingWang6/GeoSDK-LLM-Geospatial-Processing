def build_ndvi(image):
    b3 = select_bands(image, names=['B3'])
    b4 = select_bands(image, names=['B4'])
    b8 = select_bands(image, names=['B8'])

    denominator = add_rasters(b8, b4)
    numerator = subtract_rasters(b8, b4)

    ndvi = divide_rasters(numerator, denominator)
    ndvi = rename_bands(ndvi, names=['NDVI'])

    denom_abs = absolute_raster(denominator)
    denom_ok = compare_raster(denom_abs, scalar=1e-6, predicate='gt')
    ndvi = mask_raster(ndvi, denom_ok)
    return ndvi


def validity_condition(image):
    c_ge = compare_raster(image, scalar=0, predicate='ge')
    c_le = compare_raster(image, scalar=0, predicate='le')
    c_sum = add_rasters(c_ge, c_le)
    c_value = compare_raster(c_sum, scalar=0, predicate='gt')
    c_finite = compare_raster(absolute_raster(image), scalar=1e300, predicate='lt')
    return multiply_rasters(c_value, c_finite)


# DSM elevation bands
dsm = read_raster('dsm_nj')
elev_class = reclassify_raster(dsm, breaks=[50, 100, 150], values=[1, 2, 3, 4])
elev_class = rename_bands(elev_class, names=['elev_band'])

polys = polygonize_raster(
    elev_class,
    band='elev_band',
    code_field='elev_band',
    area_field='area'
)
bands = vector_dissolve(polys, by=['elev_band'])
bands = vector_complete(bands, field='elev_band', values=[1, 2, 3, 4], zero_fields=[])

# DSM pixel counts per band
dsm_counts = zonal_statistics(
    elev_class,
    bands,
    band='elev_band',
    statistics=['count'],
    prefix='dsm'
)
dsm_counts = rename_vector_fields(dsm_counts, old=['dsm_count'], new=['n_dsm'])

# NDVI for both dates
may = read_raster('img_may')
nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

ndvi_may = build_ndvi(may)
ndvi_nov = build_ndvi(nov)

valid_may = validity_condition(ndvi_may)
valid_nov = validity_condition(ndvi_nov)
valid_pair = compare_raster(mask_pair, scalar=0.5, predicate='gt')

common = multiply_rasters(valid_may, valid_nov)
common = multiply_rasters(common, valid_pair)

may_common = mask_raster(ndvi_may, common)
nov_common = mask_raster(ndvi_nov, common)

may_common = rename_bands(may_common, names=['may_ndvi'])
nov_common = rename_bands(nov_common, names=['nov_ndvi'])

# 3x3 10 m pixels -> 30 m blocks, requiring at least 5 common valid pixels
may30 = raster_aggregate(may_common, factor=3, min_valid=5)
nov30 = raster_aggregate(nov_common, factor=3, min_valid=5)

may30 = rename_bands(may30, names=['may_ndvi'])
nov30 = rename_bands(nov30, names=['nov_ndvi'])

delta30 = subtract_rasters(nov30, may30)
delta30 = rename_bands(delta30, names=['delta_ndvi'])

# Zonal image statistics per elevation band
may_stats = zonal_statistics(
    may30,
    bands,
    band='may_ndvi',
    statistics=['count', 'mean'],
    prefix='may'
)
may_stats = rename_vector_fields(
    may_stats,
    old=['may_count', 'may_mean'],
    new=['n_pair30', 'may_ndvi_mean']
)

nov_stats = zonal_statistics(
    nov30,
    bands,
    band='nov_ndvi',
    statistics=['count', 'mean'],
    prefix='nov'
)
nov_stats = rename_vector_fields(
    nov_stats,
    old=['nov_mean'],
    new=['nov_ndvi_mean']
)

delta_stats = zonal_statistics(
    delta30,
    bands,
    band='delta_ndvi',
    statistics=['count', 'mean'],
    prefix='delta'
)
delta_stats = rename_vector_fields(
    delta_stats,
    old=['delta_mean'],
    new=['delta_ndvi_mean']
)

# Combine results
result_vec = vector_join(
    dsm_counts,
    may_stats,
    on=['elev_band'],
    fields=['n_pair30', 'may_ndvi_mean']
)
result_vec = vector_join(
    result_vec,
    nov_stats,
    on=['elev_band'],
    fields=['nov_ndvi_mean']
)
result_vec = vector_join(
    result_vec,
    delta_stats,
    on=['elev_band'],
    fields=['delta_ndvi_mean']
)

result_vec = select_fields(
    result_vec,
    names=[
        'elev_band',
        'n_dsm',
        'n_pair30',
        'may_ndvi_mean',
        'nov_ndvi_mean',
        'delta_ndvi_mean'
    ]
)

result = result_vec