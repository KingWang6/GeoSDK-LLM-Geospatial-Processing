# Load inputs
campus = read_vector('campus')
sports = read_vector('sports')
green = read_vector('green')
water = read_vector('water')

# Reproject all data to EPSG:32650 for metric distances and areas
campus_utm = reproject_vector(campus, crs='EPSG:32650')
sports_utm = reproject_vector(sports, crs='EPSG:32650')
green_utm = reproject_vector(green, crs='EPSG:32650')
water_utm = reproject_vector(water, crs='EPSG:32650')

# Restrict green and water to the campus area
green_on_campus = clip_vector(green_utm, campus_utm)
water_on_campus = clip_vector(water_utm, campus_utm)

# 50 m buffer around each sports facility
sports_buffers = buffer_vector(sports_utm, distance=50.0)

# De-duplicated area of campus green within each 50 m buffer
buffers_with_green_area = vector_overlap_area(
    sports_buffers,
    green_on_campus,
    field='green50_m2'
)

# Attach the green area to the original sports features
sports_with_green = vector_join(
    sports_utm,
    buffers_with_green_area,
    on=['source_id'],
    fields=['green50_m2']
)

# Shortest planar distance to the nearest campus water body
sports_with_nearest = vector_nearest(
    sports_with_green,
    water_on_campus,
    k=1,
    id_field='source_id',
    prefix='nearest',
    exclude_self=False
)

# Rename nearest-water fields to the required names
renamed = rename_vector_fields(
    sports_with_nearest,
    old=['nearest_id', 'nearest_distance'],
    new=['nearest_water_id', 'water_dist_m']
)

# Keep only the required fields; original sports geometry is preserved
result = select_fields(
    renamed,
    names=['source_id', 'green50_m2', 'nearest_water_id', 'water_dist_m']
)