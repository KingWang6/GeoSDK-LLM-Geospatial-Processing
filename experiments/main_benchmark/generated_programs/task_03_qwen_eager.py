district = read_vector('district')
metro = read_vector('metro')

# Reproject to EPSG:32650 for planar operations
district = reproject_vector(district, crs='EPSG:32650')
metro = reproject_vector(metro, crs='EPSG:32650')

# Create 1000m planar buffer around each metro station
buffers = buffer_vector(metro, distance=1000.0)

# Clip buffers to district boundary (preserves rows with empty geometry if no intersection)
clipped = clip_vector(buffers, district)

# Compute total area of each clipped buffer
clipped = vector_measure(clipped, field='total_m2', metric='area')

# Compute overlap area with union of OTHER stations' clipped buffers (exclude self by source_id)
clipped = vector_overlap_area(clipped, clipped, field='overlap_m2', exclude_matching='source_id')

# Compute exclusive area = total - overlap
clipped = vector_calculate(clipped, field='exclusive_m2', operation='subtract', left='total_m2', right='overlap_m2')

# Select only required fields
result = select_fields(clipped, names=['source_id', 'total_m2', 'overlap_m2', 'exclusive_m2'])