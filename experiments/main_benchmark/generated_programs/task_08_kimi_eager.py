bus = read_vector('bus_stops')
reach15 = read_vector('reach15')
reach30 = read_vector('reach30')
reach45 = read_vector('reach45')

bus = reproject_vector(bus, crs='EPSG:32650')
reach15 = reproject_vector(reach15, crs='EPSG:32650')
reach30 = reproject_vector(reach30, crs='EPSG:32650')
reach45 = reproject_vector(reach45, crs='EPSG:32650')

zone15 = vector_dissolve(reach15)
zone30 = vector_dissolve(reach30)
zone45 = vector_dissolve(reach45)

zone15 = vector_set_property(zone15, field='minutes', value=15)
zone30 = vector_set_property(zone30, field='minutes', value=30)
zone45 = vector_set_property(zone45, field='minutes', value=45)

# 15 minutes
rec15 = vector_spatial_count(zone15, bus, field='bus_records')
xy15 = vector_spatial_count(zone15, bus, field='bus_unique_xy', unique_by='xy_id')
new15 = vector_spatial_count(zone15, bus, field='new_unique_xy', unique_by='xy_id')

zone15 = vector_join(zone15, rec15, on=[], fields=['bus_records'])
zone15 = vector_join(zone15, xy15, on=[], fields=['bus_unique_xy'])
zone15 = vector_join(zone15, new15, on=[], fields=['new_unique_xy'])

# 30 minutes
rec30 = vector_spatial_count(zone30, bus, field='bus_records')
xy30 = vector_spatial_count(zone30, bus, field='bus_unique_xy', unique_by='xy_id')
diff30 = vector_difference(zone30, zone15)
new30 = vector_spatial_count(diff30, bus, field='new_unique_xy', unique_by='xy_id')

zone30 = vector_join(zone30, rec30, on=[], fields=['bus_records'])
zone30 = vector_join(zone30, xy30, on=[], fields=['bus_unique_xy'])
zone30 = vector_join(zone30, new30, on=[], fields=['new_unique_xy'])

# 45 minutes
rec45 = vector_spatial_count(zone45, bus, field='bus_records')
xy45 = vector_spatial_count(zone45, bus, field='bus_unique_xy', unique_by='xy_id')
earlier = vector_dissolve(vector_concat(zone15, zone30))
diff45 = vector_difference(zone45, earlier)
new45 = vector_spatial_count(diff45, bus, field='new_unique_xy', unique_by='xy_id')

zone45 = vector_join(zone45, rec45, on=[], fields=['bus_records'])
zone45 = vector_join(zone45, xy45, on=[], fields=['bus_unique_xy'])
zone45 = vector_join(zone45, new45, on=[], fields=['new_unique_xy'])

result = vector_concat(vector_concat(zone15, zone30), zone45)
result = select_fields(result, names=['minutes', 'bus_records', 'bus_unique_xy', 'new_unique_xy'])