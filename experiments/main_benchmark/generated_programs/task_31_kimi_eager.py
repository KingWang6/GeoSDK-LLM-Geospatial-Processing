# Load inputs
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')
dsm_nj = read_raster('dsm_nj')

# Work in EPSG:32650 for metric distances and areas
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')

# Keep only stations whose center is covered by the AOI
stations = filter_features(metro_32650, aoi_32650, predicate='covered_by')

# Build mutually exclusive rings: 0-250 m (ring_id=1) and 250-750 m (ring_id=2)
rings = create_buffer_rings(stations, radii=[250, 750])
rings = clip_vector(rings, aoi_32650)

# NDVI for each date
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Denominator masks: |B8 + B4| > 1e-6
b8_may = select_bands(img_may, names=['B8'])
b4_may = select_bands(img_may, names=['B4'])
denom_may = add_rasters(b8_may, other=b4_may)
denom_may_valid = compare_raster(absolute_raster(denom_may), scalar=1e-6, predicate='gt')

b8_nov = select_bands(img_nov, names=['B8'])
b4_nov = select_bands(img_nov, names=['B4'])
denom_nov = add_rasters(b8_nov, other=b4_nov)
denom_nov_valid = compare_raster(absolute_raster(denom_nov), scalar=1e-6, predicate='gt')

# mask_pair == 1 condition
mask_valid = compare_raster(mask_pair, scalar=1, predicate='eq')

# Keep NDVI only where the index is valid and mask_pair == 1
ndvi_may_valid = mask_raster(mask_raster(ndvi_may, denom_may_valid), mask_valid)
ndvi_nov_valid = mask_raster(mask_raster(ndvi_nov, denom_nov_valid), mask_valid)

# Delta NDVI: November minus May
delta_ndvi = subtract_rasters(ndvi_nov_valid, other=ndvi_may_valid)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

# Zonal statistics on the 10 m delta NDVI support (pixel centers)
stats_ndvi = zonal_statistics_centers(
    delta_ndvi, rings, band='delta_ndvi',
    statistics=['count', 'mean'], prefix='ndvi'
)

# Zonal statistics on the original 30 m DSM support (pixel centers)
stats_dsm = zonal_statistics_centers(
    dsm_nj, rings, band='Elevation',
    statistics=['count', 'mean'], prefix='dsm'
)

# Join DSM statistics to NDVI statistics by station and ring
result = vector_join(
    stats_ndvi, stats_dsm,
    on=['source_id', 'ring_id'],
    fields=['dsm_count', 'dsm_mean']
)

# Rename to required output fields
result = rename_vector_fields(
    result,
    old=['ndvi_count', 'ndvi_mean', 'dsm_count', 'dsm_mean'],
    new=['n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean']
)

# Keep only required fields and geometry
result = select_fields(
    result,
    names=['source_id', 'ring_id', 'n_ndvi10', 'delta_ndvi_mean',
           'n_dsm30', 'elevation_mean']
)