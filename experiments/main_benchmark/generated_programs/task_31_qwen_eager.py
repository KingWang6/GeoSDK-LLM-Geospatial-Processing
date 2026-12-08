# Read inputs
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')
dsm_nj = read_raster('dsm_nj')

# Reproject vectors to EPSG:32650 for planar operations
metro = reproject_vector(metro, crs='EPSG:32650')
aoi_nj = reproject_vector(aoi_nj, crs='EPSG:32650')

# Filter metro stations whose centers are within AOI
metro_in = filter_features(metro, aoi_nj, predicate='covered_by')

# Create buffer rings: ring_id=1 (0-250m), ring_id=2 (250-750m)
rings = create_buffer_rings(metro_in, radii=[250, 750])

# Clip rings to AOI
rings = clip_vector(rings, aoi_nj)

# Compute NDVI for May and Nov
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Delta NDVI = Nov - May (mask propagation handles invalid NDVI cells)
delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)

# Mask to only pixels where mask_pair=1 (both dates valid)
mask_band = select_bands(mask_pair, names=['both_dates_valid_1'])
delta_masked = mask_raster(delta_ndvi, mask_band)

# Zonal statistics on pixel centers for NDVI delta
ndvi_stats = zonal_statistics_centers(delta_masked, rings, band='NDVI', statistics=['count', 'mean'], prefix='ndvi')

# Zonal statistics on pixel centers for DSM elevation
dsm_stats = zonal_statistics_centers(dsm_nj, rings, band='Elevation', statistics=['count', 'mean'], prefix='dsm')

# Join NDVI and DSM stats on source_id and ring_id
result = vector_join(ndvi_stats, dsm_stats, on=['source_id', 'ring_id'], fields=['dsm_count', 'dsm_mean'])

# Rename to output field names
result = rename_vector_fields(result, old=['ndvi_count', 'ndvi_mean', 'dsm_count', 'dsm_mean'], new=['n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean'])

# Select only required fields
result = select_fields(result, names=['source_id', 'ring_id', 'n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean'])