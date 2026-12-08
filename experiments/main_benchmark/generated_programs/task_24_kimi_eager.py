district = read_vector('district')
bus_routes = read_vector('bus_routes')
metro = read_vector('metro')

district_32650 = reproject_vector(district, crs='EPSG:32650')
bus_32650 = reproject_vector(bus_routes, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')

bus_clipped = clip_vector(bus_32650, district_32650)

bus_with_length = vector_measure(
    bus_clipped,
    field='inside_length_m',
    metric='length'
)

bus_with_count = vector_spatial_count(
    bus_with_length,
    metro_32650,
    field='near_metro_count',
    unique_by='source_id',
    distance=400
)

final = select_fields(
    bus_with_count,
    names=['source_id', 'inside_length_m', 'near_metro_count']
)

result = outputs('result', final)