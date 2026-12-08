aoi = read_vector('aoi_nj')
img = read_raster('img_may')
dsm = read_raster('dsm_nj')

# Reproject AOI to match raster CRS (EPSG:32650)
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')

# Create 2x2 grid over AOI bounding box
grid = vector_grid(aoi_utm, columns=2, rows=2, field='grid_id')

# Compute NDWI = (B3 - B8) / (B3 + B8)
ndwi = normalized_difference(img, 'B3', 'B8', name='NDWI')

# Zonal statistics for NDWI (10m) using pixel-center coverage
ndwi_stats = zonal_statistics_centers(ndwi, grid, band='NDWI', statistics=['count', 'mean'], prefix='ndwi')

# Zonal statistics for DSM (30m) using pixel-center coverage
dsm_stats = zonal_statistics_centers(dsm, grid, band='Elevation', statistics=['count', 'mean'], prefix='dsm')

# Join DSM stats onto NDWI stats by grid_id
combined = vector_join(ndwi_stats, dsm_stats, on=['grid_id'], fields=['dsm_count', 'dsm_mean'])

# Rename fields to match output specification
combined = rename_vector_fields(combined, old=['ndwi_count', 'ndwi_mean', 'dsm_count', 'dsm_mean'], new=['n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean'])

# Select only required fields (geometry preserved automatically)
result = select_fields(combined, names=['grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean'])