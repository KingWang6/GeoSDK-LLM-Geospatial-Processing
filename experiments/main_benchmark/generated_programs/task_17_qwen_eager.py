# Read inputs
bus_routes = read_vector('bus_routes')
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
dsm_nj = read_raster('dsm_nj')

# Reproject vectors to EPSG:32650 for metric operations
bus_routes_32650 = reproject_vector(bus_routes, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')

# Filter metro stations whose center falls within the AOI
metro_in_aoi = filter_features(metro_32650, aoi_32650, predicate='within')

# Buffer metro stations by 400m
metro_buffer = buffer_vector(metro_in_aoi, distance=400)

# Dissolve (merge) all metro buffers
metro_dissolved = vector_dissolve(metro_buffer)

# Intersect merged buffer with AOI to get the target zone
zone = clip_vector(metro_dissolved, aoi_32650)

# Sample bus routes every 50m within the zone (clips lines to zone, preserves traversals)
sampled = vector_sample_lines(bus_routes_32650, zone, distance=50)

# Sample DSM elevation at each point
sampled_with_height = raster_sample(dsm_nj, sampled, band='Elevation', field='height_m')

# Compute delta_height_m: current minus previous within each (source_id, part_id) group, ordered by chainage_m
result = vector_lag_difference(
    sampled_with_height,
    field='height_m',
    output='delta_height_m',
    by=['source_id', 'part_id'],
    order='chainage_m'
)

# Select only the required output fields
result = select_fields(result, names=['source_id', 'part_id', 'chainage_m', 'height_m', 'delta_height_m'])