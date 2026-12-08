r15 = geo.vector('reach15')
r30 = geo.vector('reach30')
r45 = geo.vector('reach45')
bus = geo.vector('bus_routes')

r15_32650 = r15.reproject('EPSG:32650')
r30_32650 = r30.reproject('EPSG:32650')
r45_32650 = r45.reproject('EPSG:32650')
bus_32650 = bus.reproject('EPSG:32650')

a15 = r15_32650.dissolve()
a30 = r30_32650.dissolve()
a45 = r45_32650.dissolve()

a30_new = a30.difference(a15)
union_a15_a30 = a15.concat(a30_new)
a45_new = a45.difference(union_a15_a30)

bus_in_15 = bus_32650.clip(a15)
bus_in_30 = bus_32650.clip(a30_new)
bus_in_45 = bus_32650.clip(a45_new)

bus_in_15 = bus_in_15.measure('inside_length_m', 'length')
bus_in_30 = bus_in_30.measure('inside_length_m', 'length')
bus_in_45 = bus_in_45.measure('inside_length_m', 'length')

bus_in_15 = bus_in_15.filter('inside_length_m', 'gt', 0)
bus_in_30 = bus_in_30.filter('inside_length_m', 'gt', 0)
bus_in_45 = bus_in_45.filter('inside_length_m', 'gt', 0)

bus_in_15 = bus_in_15.set_property('band_id', 15)
bus_in_30 = bus_in_30.set_property('band_id', 30)
bus_in_45 = bus_in_45.set_property('band_id', 45)

bus_in_15 = bus_in_15.select_properties('band_id', 'source_id', 'inside_length_m')
bus_in_30 = bus_in_30.select_properties('band_id', 'source_id', 'inside_length_m')
bus_in_45 = bus_in_45.select_properties('band_id', 'source_id', 'inside_length_m')

combined = bus_in_15.concat(bus_in_30).concat(bus_in_45)
result = combined