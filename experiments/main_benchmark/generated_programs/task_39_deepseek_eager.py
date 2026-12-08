bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_nj_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

sampled_points = vector_sample_lines(
    bus_routes_utm,
    aoi_nj_utm,
    distance=30,
    id_field='source_id'
)

sampled_points = raster_sample(
    dsm_nj,
    sampled_points,
    band='Elevation',
    field='height_m'
)

sampled_points = vector_lag_difference(
    sampled_points,
    field='height_m',
    output='delta_height_m',
    by=['part_id'],
    order='chainage_m'
)

result = select_fields(
    sampled_points,
    names=[
        'source_id',
        'part_id',
        'chainage_m',
        'height_m',
        'delta_height_m'
    ]
)