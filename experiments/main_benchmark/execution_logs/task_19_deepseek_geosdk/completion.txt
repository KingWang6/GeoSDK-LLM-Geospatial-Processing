bus = geo.vector('bus_routes')
aoi = geo.vector('aoi_nj')
dsm = geo.raster('dsm_nj')

bus_utm = bus.reproject('EPSG:32650')
aoi_utm = aoi.reproject('EPSG:32650')

fmax = dsm.focal('max', 7)
fmin = dsm.focal('min', 7)
relief = fmax.subtract(fmin)
relief = relief.rename('relief_7_m')

samples = bus_utm.sample_lines(aoi_utm, 90, id_field='source_id')
sampled = relief.sample(samples, 'relief_7_m', field='relief_7_m')
delta = sampled.lag_difference('relief_7_m', 'delta_relief_7_m', ['source_id', 'part_id'], 'chainage_m')
final_points = delta.select_properties('source_id', 'part_id', 'chainage_m', 'relief_7_m', 'delta_relief_7_m')

result = final_points