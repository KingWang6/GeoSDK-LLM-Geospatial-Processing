routes = geo.vector('bus_routes')
aoi = geo.vector('aoi_nj')
img_may = geo.raster('img_may')
img_nov = geo.raster('img_nov')
mask = geo.raster('mask_pair')

routes_32650 = routes.reproject('EPSG:32650')
aoi_32650 = aoi.reproject('EPSG:32650')

routes_renamed = routes_32650.rename_properties(old=['source_id'], new=['orig_source_id'])
routes_id = routes_renamed.row_id(field='source_id', start=0)

b8_may = img_may.select('B8')
b4_may = img_may.select('B4')
num_may = b8_may.subtract(b4_may)
den_may = b8_may.add(b4_may)
valid_den_may = den_may.abs().compare('gt', 1e-6)
ndvi_may = num_may.divide(den_may.mask(valid_den_may)).rename('ndvi')

b8_nov = img_nov.select('B8')
b4_nov = img_nov.select('B4')
num_nov = b8_nov.subtract(b4_nov)
den_nov = b8_nov.add(b4_nov)
valid_den_nov = den_nov.abs().compare('gt', 1e-6)
ndvi_nov = num_nov.divide(den_nov.mask(valid_den_nov)).rename('ndvi')

mask_one = mask.select('both_dates_valid_1').compare('eq', 1)
delta_raster = ndvi_nov.subtract(ndvi_may).mask(mask_one).rename('delta_ndvi')

samples = routes_id.sample_lines(aoi_32650, 80, id_field='source_id')

samples_may = ndvi_may.sample(samples, band='ndvi', field='ndvi_may')
samples_nov = ndvi_nov.sample(samples_may, band='ndvi', field='ndvi_nov')
samples_delta = delta_raster.sample(samples_nov, band='delta_ndvi', field='delta_ndvi')

result = samples_delta.select_properties('source_id', 'part_id', 'chainage_m', 'ndvi_may', 'ndvi_nov', 'delta_ndvi')