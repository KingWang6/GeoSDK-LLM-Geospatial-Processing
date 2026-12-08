aoi = read_vector('aoi_nj')
aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
grid = vector_grid(aoi_32650, columns=2, rows=2, field='grid_id')

img = read_raster('img_may')
b3 = select_bands(img, names=['B3'])
b8 = select_bands(img, names=['B8'])

ndwi_num = subtract_rasters(b3, b8)
ndwi_den = add_rasters(b3, b8)
abs_den = absolute_raster(ndwi_den)
valid_den = compare_raster(abs_den, scalar=1e-6, predicate='gt')
ndwi_raw = divide_rasters(ndwi_num, ndwi_den)
ndwi = mask_raster(ndwi_raw, valid_den)
ndwi = rename_bands(ndwi, names=['NDWI'])

dsm = read_raster('dsm_nj')

stats_ndwi = zonal_statistics_centers(
    ndwi, grid, band='NDWI', statistics=['count', 'mean']
)
stats_dsm = zonal_statistics_centers(
    dsm, grid, band='Elevation', statistics=['count', 'mean']
)

stats_ndwi = rename_vector_fields(
    stats_ndwi,
    old=['stat_count', 'stat_mean'],
    new=['n_ndwi10', 'ndwi_mean']
)
stats_dsm = rename_vector_fields(
    stats_dsm,
    old=['stat_count', 'stat_mean'],
    new=['n_dsm30', 'elevation_mean']
)

combined = vector_join(
    stats_ndwi,
    stats_dsm,
    on=['grid_id'],
    fields=['n_dsm30', 'elevation_mean']
)

result = select_fields(
    combined,
    names=['grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean']
)