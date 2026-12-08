districts = read_vector('districts')
offices = read_vector('offices')

districts_with_count = vector_spatial_count(
    districts,
    offices,
    field='office_count'
)

districts_with_area = vector_measure(
    districts_with_count,
    field='area_m2',
    metric='area'
)

result = select_fields(
    districts_with_area,
    names=['source_id', 'area_m2', 'office_count']
)

result = outputs(names=['result'], values=[result])