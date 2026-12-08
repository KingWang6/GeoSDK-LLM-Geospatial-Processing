r15 = geo.vector('reach15').reproject('EPSG:32650')
r30 = geo.vector('reach30').reproject('EPSG:32650')
r45 = geo.vector('reach45').reproject('EPSG:32650')
routes = geo.vector('bus_routes').reproject('EPSG:32650')

a15 = r15.dissolve()
a30 = r30.dissolve()
a45 = r45.dissolve()

a30_new = a30.difference(a15)
a45_new = a45.difference(a15.concat(a30))

b15 = routes.clip(a15).dissolve(['source_id']).measure('inside_length_m', 'length').set_property('band_id', 15).filter('inside_length_m', 'gt', 0).select_properties('band_id', 'source_id', 'inside_length_m')
b30 = routes.clip(a30_new).dissolve(['source_id']).measure('inside_length_m', 'length').set_property('band_id', 30).filter('inside_length_m', 'gt', 0).select_properties('band_id', 'source_id', 'inside_length_m')
b45 = routes.clip(a45_new).dissolve(['source_id']).measure('inside_length_m', 'length').set_property('band_id', 45).filter('inside_length_m', 'gt', 0).select_properties('band_id', 'source_id', 'inside_length_m')

result = b15.concat(b30).concat(b45)