campus = read_vector('campus')
sports = read_vector('sports')

# Reproject to EPSG:32650
campus = reproject_vector(campus, crs='EPSG:32650')
sports = reproject_vector(sports, crs='EPSG:32650')

# Dissolve campus to single polygon
campus_single = vector_dissolve(campus, by=[])

# Buffer each sports facility by 150m
sports_buffer = buffer_vector(sports, distance=150)

# Dissolve all buffers into one union
dissolved_buffer = vector_dissolve(sports_buffer, by=[])

# Clip dissolved buffer to campus boundary
clipped_buffer = clip_vector(dissolved_buffer, campus_single)

# Compute uncovered area = campus minus clipped buffer
uncovered = vector_difference(campus_single, clipped_buffer)

# Measure campus area
campus_measured = vector_measure(campus_single, field='campus_m2', metric='area')

# Measure total uncovered area
uncovered_measured = vector_measure(uncovered, field='uncovered_total_m2', metric='area')

# Explode uncovered into connected patches
patches = vector_explode(uncovered)

# Sort by geometry bounds then WKB for stable ordering
patches = sort_by_geometry(patches)

# Assign patch_id starting from 1
patches = vector_row_id(patches, field='patch_id', start=1)

# Measure each patch area
patches = vector_measure(patches, field='patch_m2', metric='area')

# Add join key to attach scalar values to each patch
campus_measured = vector_set_property(campus_measured, field='join_key', value=1)
uncovered_measured = vector_set_property(uncovered_measured, field='join_key', value=1)
patches = vector_set_property(patches, field='join_key', value=1)

# Join campus_m2 to each patch
patches = vector_join(patches, campus_measured, on=['join_key'], fields=['campus_m2'])

# Join uncovered_total_m2 to each patch
patches = vector_join(patches, uncovered_measured, on=['join_key'], fields=['uncovered_total_m2'])

# Compute covered area and covered_ratio
patches = vector_calculate(patches, field='covered_m2', operation='subtract', left='campus_m2', right='uncovered_total_m2')
patches = vector_calculate(patches, field='covered_ratio', operation='divide', left='covered_m2', right='campus_m2')

# Select only required fields
patches = select_fields(patches, names=['patch_id', 'patch_m2', 'uncovered_total_m2', 'campus_m2', 'covered_ratio'])

result = patches