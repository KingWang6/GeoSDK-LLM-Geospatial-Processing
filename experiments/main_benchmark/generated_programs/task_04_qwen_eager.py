# Read inputs
district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

# Reproject to EPSG:32650
district = reproject_vector(district, crs='EPSG:32650')
metro = reproject_vector(metro, crs='EPSG:32650')
bus_stops = reproject_vector(bus_stops, crs='EPSG:32650')

# Dissolve district to single polygon
district = vector_dissolve(district, by=[])

# Buffer: bus 300m, metro 800m
bus_buffers = buffer_vector(bus_stops, distance=300)
metro_buffers = buffer_vector(metro, distance=800)

# Dissolve each type to eliminate overlapping coverage within same type
bus_zone = vector_dissolve(bus_buffers, by=[])
metro_zone = vector_dissolve(metro_buffers, by=[])

# Compute 4 mutually exclusive regions within district

# both = bus_zone ∩ metro_zone ∩ district
both = clip_vector(bus_zone, metro_zone)
both = clip_vector(both, district)
both = vector_set_property(both, field='category', value='both')

# bus_only = (bus_zone - metro_zone) ∩ district
bus_only = vector_difference(bus_zone, metro_zone)
bus_only = clip_vector(bus_only, district)
bus_only = vector_set_property(bus_only, field='category', value='bus_only')

# metro_only = (metro_zone - bus_zone) ∩ district
metro_only = vector_difference(metro_zone, bus_zone)
metro_only = clip_vector(metro_only, district)
metro_only = vector_set_property(metro_only, field='category', value='metro_only')

# neither = district - bus_zone - metro_zone
neither = vector_difference(district, bus_zone)
neither = vector_difference(neither, metro_zone)
neither = vector_set_property(neither, field='category', value='neither')

# Concatenate all four categories
result = vector_concat(both, bus_only)
result = vector_concat(result, metro_only)
result = vector_concat(result, neither)

# Compute area for each category
result = vector_measure(result, field='area_m2', metric='area')

# Compute district total area for ratio
district_area_vec = vector_measure(district, field='district_area', metric='area')
district_area_vec = vector_set_property(district_area_vec, field='join_key', value=1)

# Join district area to result and compute ratio
result = vector_set_property(result, field='join_key', value=1)
result = vector_join(result, district_area_vec, on=['join_key'], fields=['district_area'])
result = vector_calculate(result, field='district_ratio', operation='divide', left='area_m2', right='district_area')

# Select only required fields (geometry preserved)
result = select_fields(result, names=['category', 'area_m2', 'district_ratio'])