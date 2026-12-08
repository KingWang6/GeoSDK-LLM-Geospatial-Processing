district = read_vector('district')
bus_routes = read_vector('bus_routes')
metro = read_vector('metro')

district_utm = reproject_vector(district, crs='EPSG:32650')
bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
metro_utm = reproject_vector(metro, crs='EPSG:32650')

bus_clipped = clip_vector(bus_routes_utm, district_utm)
bus_dissolved = vector_dissolve(bus_clipped, by=['source_id'])
bus_measured = vector_measure(bus_dissolved, field='inside_length_m', metric='length')
bus_nonempty = vector_filter(bus_measured, field='inside_length_m', predicate='gt', value=0)
bus_with_counts = vector_spatial_count(
    bus_nonempty,
    metro_utm,
    field='near_metro_count',
    unique_by='source_id',
    distance=400
)

result = select_fields(
    bus_with_counts,
    names=['source_id', 'inside_length_m', 'near_metro_count']
)