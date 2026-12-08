district = read_vector('district')
metro = read_vector('metro')

if 'source_id' not in metro.columns:
    metro = vector_row_id(metro, field='source_id', start=0)

district_utm = reproject_vector(district, crs='EPSG:32650')
metro_utm = reproject_vector(metro, crs='EPSG:32650')

station_buffers = buffer_vector(metro_utm, distance=1000)
station_areas = clip_vector(station_buffers, district_utm)
station_areas = vector_measure(station_areas, field='total_m2', metric='area')

station_overlaps = vector_overlap_area(
    station_areas,
    station_areas,
    field='overlap_m2',
    exclude_matching='source_id'
)

station_exclusive = vector_calculate(
    station_overlaps,
    field='exclusive_m2',
    operation='subtract',
    left='total_m2',
    right='overlap_m2'
)

result = select_fields(
    station_exclusive,
    names=['source_id', 'total_m2', 'overlap_m2', 'exclusive_m2']
)