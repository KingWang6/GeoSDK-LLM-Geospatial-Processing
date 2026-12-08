bus_stops = read_vector('bus_stops')
reach15 = read_vector('reach15')
reach30 = read_vector('reach30')
reach45 = read_vector('reach45')

bus_stops = reproject_vector(bus_stops, crs='EPSG:32650')
reach15 = reproject_vector(reach15, crs='EPSG:32650')
reach30 = reproject_vector(reach30, crs='EPSG:32650')
reach45 = reproject_vector(reach45, crs='EPSG:32650')

rows = []
earlier_stack = None

for minutes, reach in [(15, reach15), (30, reach30), (45, reach45)]:
    base = vector_dissolve(reach, by=[])

    if earlier_stack is None:
        earlier_union = None
    else:
        earlier_union = vector_dissolve(earlier_stack, by=[])

    current_pts = filter_features(bus_stops, zones=base, predicate='intersects')

    if earlier_union is None:
        new_pts = current_pts
    else:
        new_pts = filter_features(current_pts, zones=earlier_union, predicate='disjoint')

    row = vector_spatial_count(base, bus_stops, field='bus_records')
    row = vector_spatial_count(row, bus_stops, field='bus_unique_xy', unique_by='xy_id')
    row = vector_spatial_count(row, new_pts, field='new_unique_xy', unique_by='xy_id')
    row = vector_set_property(row, field='minutes', value=minutes)

    rows.append(row)

    if earlier_stack is None:
        earlier_stack = base
    else:
        earlier_stack = vector_concat(earlier_stack, base)

result = rows[0]
for row in rows[1:]:
    result = vector_concat(result, row)

result = select_fields(
    result,
    names=['minutes', 'bus_records', 'bus_unique_xy', 'new_unique_xy']
)