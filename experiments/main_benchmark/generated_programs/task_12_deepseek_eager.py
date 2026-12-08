campus = read_vector('campus')
green = read_vector('green')
sports = read_vector('sports')
water = read_vector('water')

campus_utm = reproject_vector(campus, crs='EPSG:32650')
green_utm = reproject_vector(green, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')
water_utm = reproject_vector(water, crs='EPSG:32650')

# Restrict green space and water to the campus area; remove empty clipped geometries.
green_clipped = clip_vector(green_utm, campus_utm)
green_campus = filter_features(green_clipped, campus_utm, predicate='intersects')

water_clipped = clip_vector(water_utm, campus_utm)
water_campus = filter_features(water_clipped, campus_utm, predicate='intersects')

# Build 50 m buffers around each sports facility in EPSG:32650.
sports_buffers = buffer_vector(sports_utm, distance=50.0)

# Deduplicated green area within each facility buffer.
green_area = vector_overlap_area(
    sports_buffers,
    green_campus,
    field='green50_m2'
)
green_area_selected = select_fields(green_area, names=['source_id', 'green50_m2'])

# Attach green area to original facility geometries.
sports_with_green = vector_join(
    sports_utm,
    green_area_selected,
    on=['source_id'],
    fields=['green50_m2']
)

# Nearest campus water body; ties are resolved by smallest water source_id.
nearest = vector_nearest(
    sports_utm,
    water_campus,
    k=1,
    id_field='source_id',
    exclude_self=False,
    prefix='nearest',
    connections=False
)

nearest_renamed = rename_vector_fields(
    nearest,
    old=['nearest_id', 'nearest_distance'],
    new=['nearest_water_id', 'water_dist_m']
)
nearest_selected = select_fields(
    nearest_renamed,
    names=['source_id', 'nearest_water_id', 'water_dist_m']
)

# Attach nearest water fields while preserving original facility geometry/order.
final_joined = vector_join(
    sports_with_green,
    nearest_selected,
    on=['source_id'],
    fields=['nearest_water_id', 'water_dist_m']
)

final = select_fields(
    final_joined,
    names=['source_id', 'green50_m2', 'nearest_water_id', 'water_dist_m']
)

result = final