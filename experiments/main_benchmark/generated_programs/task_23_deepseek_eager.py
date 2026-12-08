metro = read_vector('metro')
aoi = read_vector('aoi_nj')
bus_stops = read_vector('bus_stops')

metro_utm = reproject_vector(metro, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi, crs='EPSG:32650')
bus_utm = reproject_vector(bus_stops, crs='EPSG:32650')

# Metro stations whose centers are within the AOI.
metro_aoi = filter_features(metro_utm, aoi_utm, predicate='within')

# Mutually exclusive 0-300 m and 300-600 m rings around each selected station.
rings = create_buffer_rings(metro_aoi, radii=[300, 600])
rings = rename_vector_fields(
    rings,
    old=['inner_distance', 'outer_distance'],
    new=['inner_m', 'outer_m']
)

# Inner cumulative counts: 0-300 m, including the shared 300 m boundary.
inner_buffers = buffer_vector(metro_aoi, distance=300)
inner_counts = vector_spatial_count(
    inner_buffers,
    bus_utm,
    field='record_inner'
)
inner_counts = vector_spatial_count(
    inner_counts,
    bus_utm,
    field='unique_inner',
    unique_by='xy_id'
)

# Outer cumulative record counts: 0-600 m.
outer_buffers = buffer_vector(metro_aoi, distance=600)
outer_cum = vector_spatial_count(
    outer_buffers,
    bus_utm,
    field='record_cum_600'
)

# Unique xy_id counts for the outer annulus must not be a subtraction of
# cumulative unique counts. Build a 300.000001-600 m annulus so the shared
# 300 m boundary is excluded from the outer unique count while included in
# the inner count.
special_rings = create_buffer_rings(metro_aoi, radii=[300.000001, 600])
special_outer = vector_filter(
    special_rings,
    field='ring_id',
    predicate='eq',
    value=2
)
outer_unique = vector_spatial_count(
    special_outer,
    bus_utm,
    field='unique_outer',
    unique_by='xy_id'
)

# Split the output rings.
ring1 = vector_filter(rings, field='ring_id', predicate='eq', value=1)
ring2 = vector_filter(rings, field='ring_id', predicate='eq', value=2)

# Inner ring: counts from 0-300 m buffers.
ring1_joined = vector_join(
    ring1,
    inner_counts,
    on=['source_id'],
    fields=['record_inner', 'unique_inner']
)
ring1_final = rename_vector_fields(
    ring1_joined,
    old=['record_inner', 'unique_inner'],
    new=['record_count', 'unique_xy_count']
)

# Outer ring: record_count = cumulative 600 m count - cumulative 300 m count.
# unique_xy_count comes from the annulus that excludes the shared 300 m boundary.
ring2_joined = vector_join(
    ring2,
    outer_cum,
    on=['source_id'],
    fields=['record_cum_600']
)
ring2_joined = vector_join(
    ring2_joined,
    inner_counts,
    on=['source_id'],
    fields=['record_inner']
)
ring2_joined = vector_join(
    ring2_joined,
    outer_unique,
    on=['source_id'],
    fields=['unique_outer']
)
ring2_calc = vector_calculate(
    ring2_joined,
    field='record_count',
    operation='subtract',
    left='record_cum_600',
    right='record_inner'
)
ring2_final = rename_vector_fields(
    ring2_calc,
    old=['unique_outer'],
    new=['unique_xy_count']
)

# Keep only the required output fields.
ring1_sel = select_fields(
    ring1_final,
    names=[
        'source_id',
        'ring_id',
        'inner_m',
        'outer_m',
        'record_count',
        'unique_xy_count'
    ]
)
ring2_sel = select_fields(
    ring2_final,
    names=[
        'source_id',
        'ring_id',
        'inner_m',
        'outer_m',
        'record_count',
        'unique_xy_count'
    ]
)

result = vector_concat(ring1_sel, ring2_sel)