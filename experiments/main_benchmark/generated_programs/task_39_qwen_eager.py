bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_nj_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

sampled = vector_sample_lines(bus_routes_utm, aoi_nj_utm, distance=30, id_field='source_id')

sampled_with_height = raster_sample(dsm_nj, sampled, band='Elevation', field='height_m')

result = vector_lag_difference(
    sampled_with_height,
    field='height_m',
    output='delta_height_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)