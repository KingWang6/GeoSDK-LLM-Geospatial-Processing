district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

district_proj = reproject_vector(district, crs='EPSG:32650')
metro_proj = reproject_vector(metro, crs='EPSG:32650')
bus_proj = reproject_vector(bus_stops, crs='EPSG:32650')

district_union = vector_dissolve(district_proj, by=[])

bus_buffers = buffer_vector(bus_proj, distance=300)
bus_union = vector_dissolve(bus_buffers, by=[])

metro_buffers = buffer_vector(metro_proj, distance=800)
metro_union = vector_dissolve(metro_buffers, by=[])

bus_in_district = clip_vector(bus_union, district_union)
metro_in_district = clip_vector(metro_union, district_union)

both = clip_vector(bus_in_district, metro_in_district)
bus_only = vector_difference(bus_in_district, metro_in_district)
metro_only = vector_difference(metro_in_district, bus_in_district)

coverage_rows = vector_concat(bus_in_district, metro_in_district)
coverage_union = vector_dissolve(coverage_rows, by=[])
neither = vector_difference(district_union, coverage_union)

bus_only = vector_set_property(bus_only, field='category', value='bus_only')
metro_only = vector_set_property(metro_only, field='category', value='metro_only')
both = vector_set_property(both, field='category', value='both')
neither = vector_set_property(neither, field='category', value='neither')

combined = vector_concat(bus_only, metro_only)
combined = vector_concat(combined, both)
combined = vector_concat(combined, neither)

combined = vector_measure(combined, field='area_m2', metric='area')

district_area_vec = vector_measure(district_union, field='district_area', metric='area')

combined_keyed = vector_set_property(combined, field='join_key', value=1)
district_area_keyed = vector_set_property(district_area_vec, field='join_key', value=1)

joined = vector_join(
    combined_keyed,
    district_area_keyed,
    on=['join_key'],
    fields=['district_area']
)

ratio_calc = vector_calculate(
    joined,
    field='district_ratio',
    operation='divide',
    left='area_m2',
    right='district_area'
)

final = select_fields(
    ratio_calc,
    names=['category', 'area_m2', 'district_ratio']
)

result = final