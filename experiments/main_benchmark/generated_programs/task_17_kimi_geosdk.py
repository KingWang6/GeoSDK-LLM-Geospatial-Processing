bus = geo.vector('bus_routes')
metro = geo.vector('metro')
aoi = geo.vector('aoi_nj')
dsm = geo.raster('dsm_nj')

aoi_32650 = aoi.reproject('EPSG:32650')
metro_32650 = metro.reproject('EPSG:32650')
bus_32650 = bus.reproject('EPSG:32650')

metro_in_aoi = metro_32650.spatial_filter(aoi_32650, predicate='within')
metro_buffers = metro_in_aoi.buffer(400)
metro_union = metro_buffers.dissolve()
region = metro_union.clip(aoi_32650)

bus_in_region = bus_32650.spatial_filter(region, predicate='intersects')
bus_samples = bus_in_region.sample_lines(region, 50, id_field='source_id')
sampled_heights = dsm.sample(bus_samples, 'Elevation', field='height_m')
with_deltas = sampled_heights.lag_difference('height_m', 'delta_height_m', ['source_id', 'part_id'], 'chainage_m')
result = with_deltas.select_properties('source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m')