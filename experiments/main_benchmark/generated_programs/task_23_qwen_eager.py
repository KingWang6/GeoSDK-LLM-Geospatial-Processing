# Read inputs
metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
bus_stops = read_vector('bus_stops')

# Reproject to EPSG:32650 for distance/area calculations
metro = reproject_vector(metro, crs='EPSG:32650')
aoi_nj = reproject_vector(aoi_nj, crs='EPSG:32650')
bus_stops = reproject_vector(bus_stops, crs='EPSG:32650')

# Filter metro stations whose center is within AOI
metro_in_aoi = filter_features(metro, aoi_nj, predicate='covered_by')

# Create concentric buffer rings: ring 1 = 0-300m, ring 2 = 300-600m
# Buffer ring difference naturally handles shared boundary (300m boundary belongs to inner ring)
rings = create_buffer_rings(metro_in_aoi, radii=[300, 600])

# Clip rings to AOI (rings may extend beyond AOI but counting is within intersection)
rings_clipped = clip_vector(rings, aoi_nj)

# Count bus stop records per ring (points intersecting clipped ring geometry)
rings_counted = vector_spatial_count(rings_clipped, bus_stops, field='record_count')

# Count unique xy_id per ring
rings_counted = vector_spatial_count(rings_counted, bus_stops, field='unique_xy_count', unique_by='xy_id')

# Rename distance fields to match output spec
rings_counted = rename_vector_fields(rings_counted, old=['inner_distance', 'outer_distance'], new=['inner_m', 'outer_m'])

# Select only required fields
result = select_fields(rings_counted, names=['source_id', 'ring_id', 'inner_m', 'outer_m', 'record_count', 'unique_xy_count'])