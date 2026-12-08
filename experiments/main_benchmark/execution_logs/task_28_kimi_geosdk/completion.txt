aoi = geo.vector('aoi_nj')
aoi_32650 = aoi.reproject('EPSG:32650')
grid = aoi_32650.grid(columns=2, rows=2, field='grid_id')
zones = grid.clip(aoi_32650)

img = geo.raster('img_may')
b3 = img.select('B3')
b8 = img.select('B8')
denom = b3.add(b8)
ndwi_raw = b3.subtract(b8).divide(denom)
valid = denom.abs().compare('gt', 0.000001)
ndwi_masked = ndwi_raw.mask(valid)
ndwi = ndwi_masked.rename('ndwi')

dsm = geo.raster('dsm_nj')

zones_ndwi = geo.zonal_statistics_centers(ndwi, zones, band='ndwi', statistics=['count', 'mean'], prefix='ndwi')
zones_both = geo.zonal_statistics_centers(dsm, zones_ndwi, band='Elevation', statistics=['count', 'mean'], prefix='elev')

renamed = zones_both.rename_properties(old=['ndwi_count', 'elev_count', 'elev_mean'], new=['n_ndwi10', 'n_dsm30', 'elevation_mean'])
result = renamed.select_properties('grid_id', 'n_ndwi10', 'ndwi_mean', 'n_dsm30', 'elevation_mean')