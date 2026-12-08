metro = geo.vector('metro')
aoi = geo.vector('aoi_nj')
bus_stops = geo.vector('bus_stops')

metro_in = metro.spatial_filter(aoi, predicate='within')

metro_utm = metro_in.reproject('EPSG:32650')
aoi_utm = aoi.reproject('EPSG:32650')
bus_stops_utm = bus_stops.reproject('EPSG:32650')

rings = metro_utm.rings([300, 600])
rings = rings.rename_properties(['inner_distance', 'outer_distance'], ['inner_m', 'outer_m'])

buffer_300 = metro_utm.buffer(300)
buffer_600 = metro_utm.buffer(600)

clip_300 = buffer_300.clip(aoi_utm)
clip_600 = buffer_600.clip(aoi_utm)

cum_rec_300 = clip_300.spatial_count(bus_stops_utm, field='cum_rec_300')
cum_rec_600 = clip_600.spatial_count(bus_stops_utm, field='cum_rec_600')
cum_uniq_300 = clip_300.spatial_count(bus_stops_utm, field='cum_uniq_300', unique_by='xy_id')
cum_uniq_600 = clip_600.spatial_count(bus_stops_utm, field='cum_uniq_600', unique_by='xy_id')

stats = rings.join(cum_rec_300, on=['source_id'], fields=['cum_rec_300'])
stats = stats.join(cum_rec_600, on=['source_id'], fields=['cum_rec_600'])
stats = stats.join(cum_uniq_300, on=['source_id'], fields=['cum_uniq_300'])
stats = stats.join(cum_uniq_600, on=['source_id'], fields=['cum_uniq_600'])

stats = stats.calculate(field='diff_rec', operation='subtract', left='cum_rec_600', right='cum_rec_300')
stats = stats.calculate(field='diff_uniq', operation='subtract', left='cum_uniq_600', right='cum_uniq_300')
stats = stats.calculate(field='ring_offset', operation='subtract', left='ring_id', right=1)
stats = stats.calculate(field='outer_rec', operation='multiply', left='diff_rec', right='ring_offset')
stats = stats.calculate(field='outer_uniq', operation='multiply', left='diff_uniq', right='ring_offset')
stats = stats.calculate(field='record_count', operation='add', left='cum_rec_300', right='outer_rec')
stats = stats.calculate(field='unique_xy_count', operation='add', left='cum_uniq_300', right='outer_uniq')

result = stats.select_properties('source_id', 'ring_id', 'inner_m', 'outer_m', 'record_count', 'unique_xy_count')