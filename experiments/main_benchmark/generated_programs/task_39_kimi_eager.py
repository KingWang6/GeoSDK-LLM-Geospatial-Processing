aoi = read_vector('aoi_nj')
routes = read_vector('bus_routes')
dsm = read_raster('dsm_nj')

aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
routes_32650 = reproject_vector(routes, crs='EPSG:32650')

sampled = vector_sample_lines(
    routes_32650,
    aoi_32650,
    distance=30,
    id_field='source_id'
)

sampled = raster_sample(dsm, sampled, band='Elevation', field='height_m')

sampled = vector_lag_difference(
    sampled,
    field='height_m',
    output='delta_height_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

result = select_fields(
    sampled,
    names=['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m']
)