metro = geo.vector('metro')
aoi = geo.vector('aoi_nj')
metro_32650 = metro.reproject('EPSG:32650')
aoi_32650 = aoi.reproject('EPSG:32650')
stations = metro_32650.spatial_filter(aoi_32650, predicate='covered_by')

rings = stations.rings(radii=[250, 750])
rings_aoi = rings.clip(aoi_32650)

may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')
dsm = geo.raster('dsm_nj')

may_b4 = may.select('B4')
may_b8 = may.select('B8')
may_denom = may_b8.add(may_b4)
may_valid = may_denom.abs().compare('gt', 1e-6)
may_denom_valid = may_denom.mask(may_valid)
may_ndvi = may_b8.subtract(may_b4).divide(may_denom_valid).rename('ndvi_may')

nov_b4 = nov.select('B4')
nov_b8 = nov.select('B8')
nov_denom = nov_b8.add(nov_b4)
nov_valid = nov_denom.abs().compare('gt', 1e-6)
nov_denom_valid = nov_denom.mask(nov_valid)
nov_ndvi = nov_b8.subtract(nov_b4).divide(nov_denom_valid).rename('ndvi_nov')

mask_valid = mask.compare('eq', 1)
delta_ndvi = nov_ndvi.subtract(may_ndvi).mask(mask_valid).rename('delta_ndvi')

rings_ndvi = geo.zonal_statistics_centers(delta_ndvi, rings_aoi, band='delta_ndvi', statistics=['mean', 'count'], prefix='ndvi', exclusive_by='source_id')
rings_dsm = geo.zonal_statistics_centers(dsm, rings_ndvi, band='Elevation', statistics=['mean', 'count'], prefix='dsm', exclusive_by='source_id')

renamed = rings_dsm.rename_properties(old=['ndvi_count', 'ndvi_mean', 'dsm_count', 'dsm_mean'], new=['n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean'])
result = renamed.select_properties('source_id', 'ring_id', 'n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean')