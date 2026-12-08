routes = read_vector('bus_routes')
r15 = read_vector('reach15')
r30 = read_vector('reach30')
r45 = read_vector('reach45')

crs_m = 'EPSG:32650'
routes_m = reproject_vector(routes, crs=crs_m)
r15_m = reproject_vector(r15, crs=crs_m)
r30_m = reproject_vector(r30, crs=crs_m)
r45_m = reproject_vector(r45, crs=crs_m)

a15 = vector_dissolve(r15_m, by=[])
a30 = vector_dissolve(r30_m, by=[])
a45 = vector_dissolve(r45_m, by=[])

a15_a30 = vector_dissolve(vector_concat(a15, a30), by=[])

zone15 = a15
zone30_new = vector_difference(a30, a15)
zone45_new = vector_difference(a45, a15_a30)

def band_segments(zone, band_id):
    clipped = clip_vector(routes_m, zone)
    parts = vector_explode(clipped)
    parts = vector_measure(parts, field='inside_length_m', metric='length')
    parts = vector_filter(parts, field='inside_length_m', predicate='gt', value=0)
    grouped = vector_dissolve(parts, by=['source_id'])
    grouped = vector_measure(grouped, field='inside_length_m', metric='length')
    grouped = vector_filter(grouped, field='inside_length_m', predicate='gt', value=0)
    grouped = vector_set_property(grouped, field='band_id', value=band_id)
    return grouped

b15 = band_segments(zone15, 15)
b30 = band_segments(zone30_new, 30)
b45 = band_segments(zone45_new, 45)

combined = vector_concat(vector_concat(b15, b30), b45)
result = select_fields(combined, names=['band_id', 'source_id', 'inside_length_m'])