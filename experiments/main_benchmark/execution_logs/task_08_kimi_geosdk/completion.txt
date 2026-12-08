bus = geo.vector('bus_stops').reproject('EPSG:32650')
r15 = geo.vector('reach15').reproject('EPSG:32650').dissolve()
r30 = geo.vector('reach30').reproject('EPSG:32650').dissolve()
r45 = geo.vector('reach45').reproject('EPSG:32650').dissolve()
earlier_15 = r15
earlier_15_30 = r15.concat(r30).dissolve()

q15 = r15.set_property('minutes', 15)
q15 = q15.spatial_count(bus, 'bus_records')
q15 = q15.spatial_count(bus, 'bus_unique_xy', unique_by='xy_id')
q15 = q15.spatial_count(bus, 'new_unique_xy', unique_by='xy_id')

q30 = r30.set_property('minutes', 30)
q30 = q30.spatial_count(bus, 'bus_records')
q30 = q30.spatial_count(bus, 'bus_unique_xy', unique_by='xy_id')
new30 = q30.difference(earlier_15).spatial_count(bus, 'new_unique_xy', unique_by='xy_id')
q30 = q30.join(new30.select_properties('new_unique_xy'), on=[], fields=['new_unique_xy'])

q45 = r45.set_property('minutes', 45)
q45 = q45.spatial_count(bus, 'bus_records')
q45 = q45.spatial_count(bus, 'bus_unique_xy', unique_by='xy_id')
new45 = q45.difference(earlier_15_30).spatial_count(bus, 'new_unique_xy', unique_by='xy_id')
q45 = q45.join(new45.select_properties('new_unique_xy'), on=[], fields=['new_unique_xy'])

result = q15.concat(q30).concat(q45).select_properties('minutes', 'bus_records', 'bus_unique_xy', 'new_unique_xy')