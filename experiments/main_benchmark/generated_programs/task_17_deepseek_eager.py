bus_routes = read_vector('bus_routes')
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
metro_utm = reproject_vector(metro, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

metro_in_aoi = filter_features(metro_utm, aoi_utm, predicate='within')

metro_buffers = buffer_vector(metro_in_aoi, distance=400)
merged_buffer = vector_dissolve(metro_buffers)
sample_zone = clip_vector(merged_buffer, aoi_utm)

samples = vector_sample_lines(
    bus_routes_utm,
    sample_zone,
    distance=50,
    id_field='source_id'
)

samples_with_height = raster_sample(
    dsm_nj,
    samples,
    band='Elevation',
    field='height_m'
)

samples_with_delta = vector_lag_difference(
    samples_with_height,
    field='height_m',
    output='delta_height_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

result = select_fields(
    samples_with_delta,
    names=['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m']
)