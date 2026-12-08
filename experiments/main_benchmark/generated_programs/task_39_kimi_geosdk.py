routes = geo.vector('bus_routes')
aoi = geo.vector('aoi_nj')
dsm = geo.raster('dsm_nj')

routes_32650 = routes.reproject('EPSG:32650')
aoi_32650 = aoi.reproject('EPSG:32650')

sampled = routes_32650.sample_lines(aoi_32650, 30.0, id_field='source_id')
sampled_heights = dsm.sample(sampled, 'Elevation', field='height_m')
with_deltas = sampled_heights.lag_difference('height_m', 'delta_height_m', ['source_id', 'part_id'], 'chainage_m')
result = with_deltas.select_properties('source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m')