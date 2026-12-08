aoi = read_vector('aoi_nj')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

aoi_32650 = reproject_vector(aoi, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
bus_32650 = reproject_vector(bus_stops, crs='EPSG:32650')

metro_in_aoi = filter_features(metro_32650, zones=aoi_32650, predicate='within')

rings = create_buffer_rings(metro_in_aoi, radii=[300, 600])
rings = rename_vector_fields(
    rings,
    old=['inner_distance', 'outer_distance'],
    new=['inner_m', 'outer_m']
)
rings_clip = clip_vector(rings, zones=aoi_32650)

buf300 = buffer_vector(metro_in_aoi, distance=300)
buf300_clip = clip_vector(buf300, zones=aoi_32650)
buf600 = buffer_vector(metro_in_aoi, distance=600)
buf600_clip = clip_vector(buf600, zones=aoi_32650)

cnt300 = vector_spatial_count(buf300_clip, bus_32650, field='rec_300')
cnt300u = vector_spatial_count(buf300_clip, bus_32650, field='uni_300', unique_by='xy_id')
cnt600 = vector_spatial_count(buf600_clip, bus_32650, field='rec_600')
cnt600u = vector_spatial_count(buf600_clip, bus_32650, field='uni_600', unique_by='xy_id')

c300 = select_fields(cnt300, names=['source_id', 'rec_300'])
c300u = select_fields(cnt300u, names=['source_id', 'uni_300'])
c600 = select_fields(cnt600, names=['source_id', 'rec_600'])
c600u = select_fields(cnt600u, names=['source_id', 'uni_600'])

rings_j = vector_join(rings_clip, c300, on=['source_id'], fields=['rec_300'])
rings_j = vector_join(rings_j, c300u, on=['source_id'], fields=['uni_300'])
rings_j = vector_join(rings_j, c600, on=['source_id'], fields=['rec_600'])
rings_j = vector_join(rings_j, c600u, on=['source_id'], fields=['uni_600'])

# record_count = rec_300 * (2 - ring_id) + (rec_600 - rec_300) * (ring_id - 1)
rings_j = vector_calculate(rings_j, field='t1', operation='multiply', left='rec_300', right=2)
rings_j = vector_calculate(rings_j, field='t2', operation='multiply', left='rec_300', right='ring_id')
rings_j = vector_calculate(rings_j, field='t_in', operation='subtract', left='t1', right='t2')
rings_j = vector_calculate(rings_j, field='d_rec', operation='subtract', left='rec_600', right='rec_300')
rings_j = vector_calculate(rings_j, field='t3', operation='multiply', left='d_rec', right='ring_id')
rings_j = vector_calculate(rings_j, field='t4', operation='multiply', left='d_rec', right=1)
rings_j = vector_calculate(rings_j, field='t_out', operation='subtract', left='t3', right='t4')
rings_j = vector_calculate(rings_j, field='record_count', operation='add', left='t_in', right='t_out')

# unique_xy_count = uni_300 * (2 - ring_id) + (uni_600 - uni_300) * (ring_id - 1)
rings_j = vector_calculate(rings_j, field='u1', operation='multiply', left='uni_300', right=2)
rings_j = vector_calculate(rings_j, field='u2', operation='multiply', left='uni_300', right='ring_id')
rings_j = vector_calculate(rings_j, field='u_in', operation='subtract', left='u1', right='u2')
rings_j = vector_calculate(rings_j, field='d_uni', operation='subtract', left='uni_600', right='uni_300')
rings_j = vector_calculate(rings_j, field='u3', operation='multiply', left='d_uni', right='ring_id')
rings_j = vector_calculate(rings_j, field='u4', operation='multiply', left='d_uni', right=1)
rings_j = vector_calculate(rings_j, field='u_out', operation='subtract', left='u3', right='u4')
rings_j = vector_calculate(rings_j, field='unique_xy_count', operation='add', left='u_in', right='u_out')

result = select_fields(
    rings_j,
    names=['source_id', 'ring_id', 'inner_m', 'outer_m', 'record_count', 'unique_xy_count']
)