metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

metro_proj = reproject_vector(metro, crs='EPSG:32650')
bus_proj = reproject_vector(bus_stops, crs='EPSG:32650')

metro_counts = vector_spatial_count(
    metro_proj,
    bus_proj,
    field='bus500_records',
    distance=500.0
)

metro_counts_unique = vector_spatial_count(
    metro_counts,
    bus_proj,
    field='bus500_unique_xy',
    unique_by='xy_id',
    distance=500.0
)

metro_nearest = vector_nearest(
    metro_counts_unique,
    bus_proj,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest_bus',
    connections=False
)

metro_nearest_renamed = rename_vector_fields(
    metro_nearest,
    old=['nearest_bus_distance'],
    new=['nearest_bus_m']
)

result = select_fields(
    metro_nearest_renamed,
    names=[
        'source_id',
        'bus500_records',
        'bus500_unique_xy',
        'nearest_bus_id',
        'nearest_bus_m'
    ]
)