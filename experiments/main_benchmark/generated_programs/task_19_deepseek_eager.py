bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_nj_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

dsm_max_7 = raster_focal(dsm_nj, statistic='max', size=7)
dsm_min_7 = raster_focal(dsm_nj, statistic='min', size=7)
relief_7 = subtract_rasters(dsm_max_7, dsm_min_7)
relief_7 = rename_bands(relief_7, names=['relief_7_m'])

sample_points = vector_sample_lines(
    bus_routes_utm,
    aoi_nj_utm,
    distance=90.0,
    id_field='source_id'
)

sample_points = raster_sample(
    relief_7,
    sample_points,
    band='relief_7_m',
    field='relief_7_m'
)

sample_points = vector_lag_difference(
    sample_points,
    field='relief_7_m',
    output='delta_relief_7_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

result = select_fields(
    sample_points,
    names=['source_id', 'part_id', 'chainage_m', 'relief_7_m', 'delta_relief_7_m']
)