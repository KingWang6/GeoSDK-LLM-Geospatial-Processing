# Load inputs
bus_stops = read_vector('bus_stops')
reach15 = read_vector('reach15')
reach30 = read_vector('reach30')
reach45 = read_vector('reach45')

# Dissolve each reach layer to one polygon per label
d15 = vector_dissolve(reach15)
d30 = vector_dissolve(reach30)
d45 = vector_dissolve(reach45)

# Add minutes identifier
d15 = vector_set_property(d15, field='minutes', value=15)
d30 = vector_set_property(d30, field='minutes', value=30)
d45 = vector_set_property(d45, field='minutes', value=45)

# Combine into one layer (3 rows)
reaches = vector_concat(vector_concat(d15, d30), d45)

# Count total bus records intersecting each dissolved reach
result = vector_spatial_count(reaches, bus_stops, field='bus_records')

# Count unique xy positions intersecting each dissolved reach
result = vector_spatial_count(result, bus_stops, field='bus_unique_xy', unique_by='xy_id')

# Compute new_unique_xy via geometric differences:
#   reach15: all unique xy are new (no earlier layers)
#   reach30: unique xy in (reach30 minus reach15)
#   reach45: unique xy in (reach45 minus (reach15 union reach30))
diff30 = vector_difference(d30, d15)
earlier45 = vector_dissolve(vector_concat(d15, d30))
diff45 = vector_difference(d45, earlier45)

new15 = vector_spatial_count(d15, bus_stops, field='new_unique_xy', unique_by='xy_id')
new30 = vector_spatial_count(diff30, bus_stops, field='new_unique_xy', unique_by='xy_id')
new45 = vector_spatial_count(diff45, bus_stops, field='new_unique_xy', unique_by='xy_id')

new_counts = vector_concat(vector_concat(new15, new30), new45)

# Join new_unique_xy to the main result on minutes
result = vector_join(result, new_counts, on=['minutes'], fields=['new_unique_xy'])

# Reproject to output CRS
result = reproject_vector(result, crs='EPSG:32650')

# Keep only required fields (geometry preserved automatically)
result = select_fields(result, names=['minutes', 'bus_records', 'bus_unique_xy', 'new_unique_xy'])

result = outputs(result)