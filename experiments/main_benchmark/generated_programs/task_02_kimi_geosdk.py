metro = geo.vector('metro')
bus = geo.vector('bus_stops')

metro_utm = metro.reproject('EPSG:32650')
bus_utm = bus.reproject('EPSG:32650')

records = metro_utm.spatial_count(bus_utm, field='bus500_records', distance=500)
unique = metro_utm.spatial_count(bus_utm, field='bus500_unique_xy', unique_by='xy_id', distance=500)
nearest = metro_utm.nearest(bus_utm, k=1, id_field='source_id', prefix='nearest')

out = metro_utm.join(records, on=['source_id'], fields=['bus500_records'])
out = out.join(unique, on=['source_id'], fields=['bus500_unique_xy'])
out = out.join(nearest, on=['source_id'], fields=['nearest_id', 'nearest_distance'])

out = out.rename_properties(old=['nearest_id', 'nearest_distance'], new=['nearest_bus_id', 'nearest_bus_m'])

result = out.select_properties('source_id', 'bus500_records', 'bus500_unique_xy', 'nearest_bus_id', 'nearest_bus_m')