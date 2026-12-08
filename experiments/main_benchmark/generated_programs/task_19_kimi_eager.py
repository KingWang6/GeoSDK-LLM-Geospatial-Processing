# Load inputs
dsm = read_raster('dsm_nj')
bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')

# Reproject vector data to the DSM CRS (EPSG:32650)
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')
routes_32650 = reproject_vector(bus_routes, crs='EPSG:32650')

# 7x7 focal max and min; missing neighbours or outer border become NoData automatically
focal_max = raster_focal(dsm, statistic='max', size=7)
focal_min = raster_focal(dsm, statistic='min', size=7)

# Relief = max - min
relief = subtract_rasters(focal_max, focal_min)
relief = rename_bands(relief, names=['relief_7_m'])

# Sample each bus route traversal inside the AOI every 90 m
sampled_points = vector_sample_lines(
    routes_32650,
    zones=aoi_32650,
    distance=90.0,
    id_field='source_id'
)

# Sample the 7x7 relief raster at each point
sampled_points = raster_sample(
    relief,
    points=sampled_points,
    band='relief_7_m',
    field='relief_7_m'
)

# Compute adjacent relief difference along each part (current - previous)
sampled_points = vector_lag_difference(
    sampled_points,
    field='relief_7_m',
    output='delta_relief_7_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

# Keep only the required output fields
result = select_fields(
    sampled_points,
    names=[
        'source_id',
        'part_id',
        'chainage_m',
        'relief_7_m',
        'delta_relief_7_m'
    ]
)