district = read_vector('district')
metro = read_vector('metro')

district_32650 = reproject_vector(district, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')

buffered = buffer_vector(metro_32650, distance=1000)
clipped = clip_vector(buffered, district_32650)

measured = vector_measure(clipped, field='total_m2', metric='area')
overlapped = vector_overlap_area(measured, measured, field='overlap_m2', exclude_matching='source_id')
exclusive = vector_calculate(overlapped, field='exclusive_m2', operation='subtract', left='total_m2', right='overlap_m2')

result = select_fields(exclusive, names=['source_id', 'total_m2', 'overlap_m2', 'exclusive_m2'])