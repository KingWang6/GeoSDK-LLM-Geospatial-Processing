metro = read_vector('metro')
bus = read_vector('bus_stops')

metro_utm = reproject_vector(metro, crs='EPSG:32650')
bus_utm = reproject_vector(bus, crs='EPSG:32650')

metro_counts = vector_spatial_count(
    metro_utm, bus_utm,
    field='bus500_records',
    distance=500
)

metro_unique = vector_spatial_count(
    metro_counts, bus_utm,
    field='bus500_unique_xy',
    distance=500,
    unique_by='xy_id'
)

metro_nearest = vector_nearest(
    metro_unique, bus_utm,
    k=1,
    id_field='source_id',
    prefix='nearest'
)

metro_named = rename_vector_fields(
    metro_nearest,
    old=['nearest_id', 'nearest_distance'],
    new=['nearest_bus_id', 'nearest_bus_m']
)

result = select_fields(
    metro_named,
    names=[
        'source_id',
        'bus500_records',
        'bus500_unique_xy',
        'nearest_bus_id',
        'nearest_bus_m'
    ]
)