district = read_vector('district')
metro = read_vector('metro')
bus_routes = read_vector('bus_routes')

district_32650 = reproject_vector(district, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
bus_32650 = reproject_vector(bus_routes, crs='EPSG:32650')

bus_inside = clip_vector(bus_32650, district_32650)
bus_inside = vector_measure(bus_inside, field='inside_length_m', metric='length')
bus_inside = vector_filter(bus_inside, field='inside_length_m', predicate='gt', value=0)

bus_by_route = vector_dissolve(bus_inside, by=['source_id'])
bus_by_route = vector_measure(bus_by_route, field='inside_length_m', metric='length')
bus_by_route = vector_spatial_count(
    bus_by_route,
    metro_32650,
    field='near_metro_count',
    unique_by='source_id',
    distance=100
)

result = select_fields(
    bus_by_route,
    names=['source_id', 'inside_length_m', 'near_metro_count']
)