routes = reproject_vector(read_vector('bus_routes'), crs='EPSG:32650')
reach15 = reproject_vector(read_vector('reach15'), crs='EPSG:32650')
reach30 = reproject_vector(read_vector('reach30'), crs='EPSG:32650')
reach45 = reproject_vector(read_vector('reach45'), crs='EPSG:32650')

a15 = vector_dissolve(reach15, by=[])
a30_all = vector_dissolve(reach30, by=[])
a45_all = vector_dissolve(reach45, by=[])

a30_new = vector_difference(a30_all, a15)
a15_a30 = vector_dissolve(vector_concat(a15, a30_all), by=[])
a45_new = vector_difference(a45_all, a15_a30)

def make_band_piece(zone, band_id):
    clipped = clip_vector(routes, zone)
    tagged = vector_set_property(clipped, field='band_id', value=band_id)
    measured = vector_measure(tagged, field='inside_length_m', metric='length')
    kept = vector_filter(measured, field='inside_length_m', predicate='gt', value=0)
    return select_fields(kept, names=['band_id', 'source_id', 'inside_length_m'])

piece15 = make_band_piece(a15, 15)
piece30 = make_band_piece(a30_new, 30)
piece45 = make_band_piece(a45_new, 45)

combined = vector_concat(vector_concat(piece15, piece30), piece45)
result = select_fields(combined, names=['band_id', 'source_id', 'inside_length_m'])