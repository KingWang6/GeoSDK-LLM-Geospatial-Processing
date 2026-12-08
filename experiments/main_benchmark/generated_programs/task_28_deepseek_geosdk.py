aoi = geo.vector('aoi_nj')
aoi_utm = aoi.reproject('EPSG:32650')
grid = aoi_utm.grid(columns=2, rows=2, field='grid_id')
grid_clipped = grid.clip(aoi_utm)

img = geo.raster('img_may')
dsm = geo.raster('dsm_nj')

b3 = img.select('B3')
b8 = img.select('B8')
denom = b3.add(b8)
denom_abs = denom.abs()
denom_ok = denom_abs.compare('gt', 0.000001)
ndwi = img.normalized_difference('B3', 'B8', 'ndwi')
ndwi_valid = ndwi.mask(denom_ok)

ndwi_stats = geo.zonal_statistics_centers(ndwi_valid, grid_clipped, band='ndwi', statistics=['count', 'mean'], prefix='ndwi')
ndwi_stats_renamed = ndwi_stats.rename_properties(['ndwi_count'], ['n_ndwi10'])

dsm_stats = geo.zonal_statistics_centers(dsm, grid_clipped, band='Elevation', statistics=['count', 'mean'], prefix='dsm')
dsm_stats_renamed = dsm_stats.rename_properties(['dsm_count', 'dsm_mean'], ['n_dsm30', 'elevation_mean'])

combined = ndwi_stats_renamed.join(dsm_stats_renamed, on=['grid_id'], fields=['n_dsm30', 'elevation_mean'])
result = combined.select_properties('grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean')