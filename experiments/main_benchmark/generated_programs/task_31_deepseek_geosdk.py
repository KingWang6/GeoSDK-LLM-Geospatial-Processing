metro = geo.vector('metro')
aoi = geo.vector('aoi_nj')
img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')
dsm = geo.raster('dsm_nj')

metro_utm = metro.reproject('EPSG:32650')
aoi_utm = aoi.reproject('EPSG:32650')

stations = metro_utm.spatial_filter(aoi_utm, predicate='within')
stations = stations.select_properties('source_id')

rings = stations.rings([250.0, 750.0])
rings = rings.clip(aoi_utm)

b8_may = img_may.select('B8')
b4_may = img_may.select('B4')
num_may = b8_may.subtract(b4_may)
den_may = b8_may.add(b4_may)
ndvi_may_raw = num_may.divide(den_may)
valid_may = den_may.abs().compare('gt', 0.000001)
ndvi_may = ndvi_may_raw.mask(valid_may)

b8_nov = img_nov.select('B8')
b4_nov = img_nov.select('B4')
num_nov = b8_nov.subtract(b4_nov)
den_nov = b8_nov.add(b4_nov)
ndvi_nov_raw = num_nov.divide(den_nov)
valid_nov = den_nov.abs().compare('gt', 0.000001)
ndvi_nov = ndvi_nov_raw.mask(valid_nov)

delta = ndvi_nov.subtract(ndvi_may)
mask_band = mask_pair.select('both_dates_valid_1')
mask_valid = mask_band.compare('eq', 1)
delta = delta.mask(mask_valid)
delta = delta.rename('delta_ndvi')

ndvi_stats = geo.zonal_statistics_centers(delta, rings, band='delta_ndvi', statistics=['count', 'mean'], prefix='ndvi10', exclusive_by='source_id')
ndvi_keep = ndvi_stats.select_properties('source_id', 'ring_id', 'ndvi10_count', 'ndvi10_mean')

dsm_stats = geo.zonal_statistics_centers(dsm, rings, band='Elevation', statistics=['count', 'mean'], prefix='dsm30', exclusive_by='source_id')
dsm_keep = dsm_stats.select_properties('source_id', 'ring_id', 'dsm30_count', 'dsm30_mean')

joined = ndvi_keep.join(dsm_keep, on=['source_id', 'ring_id'], fields=['dsm30_count', 'dsm30_mean'])
joined = joined.rename_properties(['ndvi10_count', 'ndvi10_mean', 'dsm30_count', 'dsm30_mean'], ['n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean'])
result = joined.select_properties('source_id', 'ring_id', 'n_ndvi10', 'delta_ndvi_mean', 'n_dsm30', 'elevation_mean')