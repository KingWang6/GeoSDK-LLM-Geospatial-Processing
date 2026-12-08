district = read_vector('district')
metro = read_vector('metro')
bus_routes = read_vector('bus_routes')

district_utm = reproject_vector(district, crs='EPSG:32650')
metro_utm = reproject_vector(metro, crs='EPSG:32650')
routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')

routes_clipped = clip_vector(routes_utm, district_utm)

routes_measured = vector_measure(
    routes_clipped,
    field='inside_length_m',
    metric='length'
)

routes_kept = vector_filter(
    routes_measured,
    field='inside_length_m',
    predicate='gt',
    value=0
)

routes_with_metro = vector_spatial_count(
    routes_kept,
    metro_utm,
    field='near_metro_count',
    unique_by='source_id',
    distance=100
)

final_routes = select_fields(
    routes_with_metro,
    names=['source_id', 'inside_length_m', 'near_metro_count']
)

result = final_routes