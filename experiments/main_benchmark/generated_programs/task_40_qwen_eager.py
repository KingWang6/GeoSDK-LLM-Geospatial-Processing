# Read inputs
dsm = read_raster('dsm_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Compute NDVI for both dates: (B8 - B4) / (B8 + B4)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Mask with mask_pair (both dates valid from SCL)
ndvi_may_masked = mask_raster(ndvi_may, mask_pair)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_pair)

# Find intersection of valid pixels (both NDVI must be valid, including denominator check)
ge_may = compare_raster(ndvi_may_masked, scalar=0, predicate='ge')
lt_may = compare_raster(ndvi_may_masked, scalar=0, predicate='lt')
any_may = add_rasters(ge_may, lt_may)

ge_nov = compare_raster(ndvi_nov_masked, scalar=0, predicate='ge')
lt_nov = compare_raster(ndvi_nov_masked, scalar=0, predicate='lt')
any_nov = add_rasters(ge_nov, lt_nov)

both_valid = multiply_rasters(any_may, any_nov)

ndvi_may_final = mask_raster(ndvi_may_masked, both_valid)
ndvi_nov_final = mask_raster(ndvi_nov_masked, both_valid)

# Aggregate 10m to 30m: factor=3, require at least 5 valid sub-pixels
ndvi_may_30 = raster_aggregate(ndvi_may_final, factor=3, min_valid=5)
ndvi_nov_30 = raster_aggregate(ndvi_nov_final, factor=3, min_valid=5)

# Delta: Nov minus May
delta_ndvi_30 = subtract_rasters(ndvi_nov_30, ndvi_may_30)

# Classify DSM into 4 elevation bands: <50→1, [50,100)→2, [100,150)→3, ≥150→4
dsm_bands = reclassify_raster(dsm, breaks=[50, 100, 150], values=[1, 2, 3, 4])

# Polygonize and dissolve to get merged geometry per band
band_polys = polygonize_raster(dsm_bands, band='Elevation')
band_polys = rename_vector_fields(band_polys, old=['code'], new=['elev_band'])
band_polys_dissolved = vector_dissolve(band_polys, by=['elev_band'])

# Ensure all 4 bands are retained even if empty
band_polys_dissolved = vector_complete(band_polys_dissolved, field='elev_band', values=[1, 2, 3, 4])

# Zonal statistics chained to accumulate columns
zones = band_polys_dissolved

# n_dsm: total DSM pixels per band
zones = zonal_statistics(dsm, zones, band='Elevation', statistics=['count'], prefix='dsm')

# n_pair30 and delta mean from the delta raster (same valid mask as both NDVI at 30m)
zones = zonal_statistics(delta_ndvi_30, zones, band='NDVI', statistics=['count', 'mean'], prefix='delta')

# May NDVI mean at 30m
zones = zonal_statistics(ndvi_may_30, zones, band='NDVI', statistics=['mean'], prefix='may')

# Nov NDVI mean at 30m
zones = zonal_statistics(ndvi_nov_30, zones, band='NDVI', statistics=['mean'], prefix='nov')

# Rename to output field names
zones = rename_vector_fields(zones,
    old=['dsm_count', 'delta_count', 'delta_mean', 'may_mean', 'nov_mean'],
    new=['n_dsm', 'n_pair30', 'delta_ndvi_mean', 'may_ndvi_mean', 'nov_ndvi_mean'])

# Select only required fields (extra_fields forbidden)
result = select_fields(zones, names=['elev_band', 'n_dsm', 'n_pair30', 'may_ndvi_mean', 'nov_ndvi_mean', 'delta_ndvi_mean'])