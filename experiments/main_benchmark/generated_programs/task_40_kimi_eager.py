# Load inputs
dsm = read_raster('dsm_nj')
may = read_raster('img_may')
nov = read_raster('img_nov')
mask = read_raster('mask_pair')

# Per-date NDVI (prepared reflectance, no further scaling)
ndvi_may = normalized_difference(may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(nov, 'B8', 'B4', name='NDVI')

# Denominator validity: |B8 + B4| > 1e-6
b8_may = select_bands(may, names=['B8'])
b4_may = select_bands(may, names=['B4'])
sum_may = rename_bands(add_rasters(b8_may, b4_may), names=['sum'])
abs_sum_may = rename_bands(absolute_raster(sum_may), names=['abs_sum'])
den_valid_may = rename_bands(
    compare_raster(abs_sum_may, scalar=1e-6, predicate='gt'),
    names=['den_valid']
)

b8_nov = select_bands(nov, names=['B8'])
b4_nov = select_bands(nov, names=['B4'])
sum_nov = rename_bands(add_rasters(b8_nov, b4_nov), names=['sum'])
abs_sum_nov = rename_bands(absolute_raster(sum_nov), names=['abs_sum'])
den_valid_nov = rename_bands(
    compare_raster(abs_sum_nov, scalar=1e-6, predicate='gt'),
    names=['den_valid']
)

# Both-date validity mask
mask_valid = rename_bands(
    compare_raster(mask, scalar=0, predicate='gt'),
    names=['mask_valid']
)

# Common valid support for both dates
valid_may = rename_bands(
    multiply_rasters(den_valid_may, mask_valid),
    names=['valid']
)
valid_nov = rename_bands(
    multiply_rasters(den_valid_nov, mask_valid),
    names=['valid']
)
common_valid = rename_bands(
    multiply_rasters(valid_may, valid_nov),
    names=['common_valid']
)

# Mask NDVI to common support
ndvi_may_masked = mask_raster(ndvi_may, common_valid)
ndvi_nov_masked = mask_raster(ndvi_nov, common_valid)

# Aggregate 10 m -> 30 m (3x3 blocks), requiring >=5 valid subpixels
may30 = rename_bands(
    raster_aggregate(ndvi_may_masked, factor=3, min_valid=5),
    names=['NDVI']
)
nov30 = rename_bands(
    raster_aggregate(ndvi_nov_masked, factor=3, min_valid=5),
    names=['NDVI']
)
delta30 = rename_bands(subtract_rasters(nov30, may30), names=['NDVI'])

# 30 m valid-block indicator (1 where >=5 common-valid subpixels, else masked)
valid_frac30 = rename_bands(
    raster_aggregate(common_valid, factor=3, min_valid=5),
    names=['valid_frac']
)
valid_block = rename_bands(
    compare_raster(valid_frac30, scalar=0, predicate='gt'),
    names=['valid_block']
)

# Classify DSM into elevation bands: <50, [50,100), [100,150), >=150
elev_class = rename_bands(
    reclassify_raster(dsm, breaks=[50, 100, 150], values=[1, 2, 3, 4]),
    names=['elev_band']
)

# Polygonize DSM elevation bands and keep only the band label
zones = polygonize_raster(elev_class, band='elev_band', code_field='elev_band')
zones = select_fields(zones, names=['elev_band'])

# Retain all four elevation bands, even if empty
zones = vector_complete(zones, field='elev_band', values=[1, 2, 3, 4], zero_fields=[])

# Zonal statistics over DSM band geometries
zones = zonal_statistics(dsm, zones, band='Elevation', statistics=['count'], prefix='dsm')
zones = zonal_statistics(valid_block, zones, band='valid_block', statistics=['sum'], prefix='pair')
zones = zonal_statistics(may30, zones, band='NDVI', statistics=['mean'], prefix='may')
zones = zonal_statistics(nov30, zones, band='NDVI', statistics=['mean'], prefix='nov')
zones = zonal_statistics(delta30, zones, band='NDVI', statistics=['mean'], prefix='delta')

# Rename to required fields
zones = rename_vector_fields(
    zones,
    old=['dsm_count', 'pair_sum', 'may_mean', 'nov_mean', 'delta_mean'],
    new=['n_dsm', 'n_pair30', 'may_ndvi_mean', 'nov_ndvi_mean', 'delta_ndvi_mean']
)

# Keep only required fields (geometry is preserved)
result = select_fields(
    zones,
    names=['elev_band', 'n_dsm', 'n_pair30', 'may_ndvi_mean', 'nov_ndvi_mean', 'delta_ndvi_mean']
)