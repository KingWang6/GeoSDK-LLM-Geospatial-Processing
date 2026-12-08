bus_routes = read_vector('bus_routes')
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

# Work in EPSG:32650 for metric distances and DSM alignment
bus_32650 = reproject_vector(bus_routes, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')

# Metro stations whose center lies within the AOI
metro_in_aoi = filter_features(metro_32650, zones=aoi_32650, predicate='within')

# 400 m buffers, merge them, then intersect with AOI
metro_buffers = buffer_vector(metro_in_aoi, distance=400)
merged_buffers = vector_dissolve(metro_buffers, by=[])
region = clip_vector(merged_buffers, zones=aoi_32650)

# Sample original bus routes within the region every 50 m
sampled_points = vector_sample_lines(
    bus_32650,
    zones=region,
    distance=50,
    id_field='source_id'
)

# Read DSM elevation at each sample point
sampled_points = raster_sample(
    dsm_nj,
    sampled_points,
    band='Elevation',
    field='height_m'
)

# Adjacent height difference along each part
sampled_points = vector_lag_difference(
    sampled_points,
    field='height_m',
    output='delta_height_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

# Keep only the required output fields
result = select_fields(
    sampled_points,
    names=['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m']
)