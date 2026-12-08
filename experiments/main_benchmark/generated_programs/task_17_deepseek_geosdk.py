bus_routes = geo.vector('bus_routes')
metro = geo.vector('metro')
aoi_nj = geo.vector('aoi_nj')
dsm_nj = geo.raster('dsm_nj')

bus_utm = bus_routes.reproject('EPSG:32650')
metro_utm = metro.reproject('EPSG:32650')
aoi_utm = aoi_nj.reproject('EPSG:32650')

metro_in = metro_utm.spatial_filter(aoi_utm, predicate='within')
metro_buf = metro_in.buffer(400)
metro_union = metro_buf.dissolve()
region = metro_union.clip(aoi_utm)

samples = bus_utm.sample_lines(region, distance=50, id_field='source_id')
samples_h = dsm_nj.sample(samples, 'Elevation', field='height_m')
samples_delta = samples_h.lag_difference(field='height_m', output='delta_height_m', by=['source_id', 'part_id'], order='chainage_m')
result = samples_delta.select_properties('source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m')