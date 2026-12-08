aoi = read_vector('aoi_nj')
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')

grid = vector_grid(aoi_utm, columns=2, rows=2, field='grid_id')
grid_clipped = clip_vector(grid, aoi_utm)

img = read_raster('img_may')
dsm = read_raster('dsm_nj')

b3 = select_bands(img, names=['B3'])
b8 = select_bands(img, names=['B8'])

denom = add_rasters(b3, other=b8)
abs_denom = absolute_raster(denom)
valid_denom = compare_raster(abs_denom, scalar=1e-6, predicate='gt')

ndwi_raw = normalized_difference(img, 'B3', 'B8', name='NDWI')
ndwi = mask_raster(ndwi_raw, valid_denom)

ndwi_stats = zonal_statistics_centers(
    ndwi,
    grid_clipped,
    band='NDWI',
    statistics=['count', 'mean'],
    prefix='ndwi'
)

elevation_stats = zonal_statistics_centers(
    dsm,
    grid_clipped,
    band='Elevation',
    statistics=['count', 'mean'],
    prefix='elevation'
)

joined = vector_join(
    ndwi_stats,
    elevation_stats,
    on=['grid_id'],
    fields=['elevation_count', 'elevation_mean']
)

renamed = rename_vector_fields(
    joined,
    old=['ndwi_count', 'elevation_count'],
    new=['n_ndwi10', 'n_dsm30']
)

result = select_fields(
    renamed,
    names=['grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean']
)