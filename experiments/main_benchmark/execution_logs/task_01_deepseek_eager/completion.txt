district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

districts_utm = reproject_vector(district, crs='EPSG:32650')
metro_utm = reproject_vector(metro, crs='EPSG:32650')
bus_utm = reproject_vector(bus_stops, crs='EPSG:32650')

counts = vector_spatial_count(districts_utm, metro_utm, field='metro_records')
counts = vector_spatial_count(counts, bus_utm, field='bus_records')
counts = vector_spatial_count(counts, bus_utm, field='bus_unique_xy', unique_by='xy_id')

result = select_fields(
    counts,
    names=['source_id', 'metro_records', 'bus_records', 'bus_unique_xy']
)