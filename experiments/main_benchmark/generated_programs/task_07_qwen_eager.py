# Read and reproject to EPSG:32650
r15 = reproject_vector(read_vector('reach15'), crs='EPSG:32650')
r30 = reproject_vector(read_vector('reach30'), crs='EPSG:32650')
r45 = reproject_vector(read_vector('reach45'), crs='EPSG:32650')

# Dissolve each into a single merged polygon
d15 = vector_dissolve(r15)
d30 = vector_dissolve(r30)
d45 = vector_dissolve(r45)

# Measure total area of each dissolved set
d15 = vector_measure(d15, field='area_m2', metric='area')
d30 = vector_measure(d30, field='area_m2', metric='area')
d45 = vector_measure(d45, field='area_m2', metric='area')

# Add minutes label
d15 = vector_set_property(d15, field='minutes', value=15)
d30 = vector_set_property(d30, field='minutes', value=30)
d45 = vector_set_property(d45, field='minutes', value=45)

# --- Layer 15: no earlier, no previous ---
d15 = vector_calculate(d15, field='new_vs_earlier_m2', operation='add', left='area_m2', right=0)
d15 = vector_set_property(d15, field='lost_vs_previous_m2', value=0)

# --- Layer 30 ---
# new_vs_earlier = area(d30 \ d15)
tmp_new_30 = vector_difference(d30, d15)
tmp_new_30 = vector_measure(tmp_new_30, field='new_vs_earlier_m2', metric='area')
d30 = vector_join(d30, tmp_new_30, on=['minutes'], fields=['new_vs_earlier_m2'])

# lost_vs_previous = area(d15 \ d30)
tmp_lost_30 = vector_difference(d15, d30)
tmp_lost_30 = vector_measure(tmp_lost_30, field='lost_val', metric='area')
tmp_lost_30 = vector_set_property(tmp_lost_30, field='minutes', value=30)
d30 = vector_join(d30, tmp_lost_30, on=['minutes'], fields=['lost_val'])
d30 = vector_rename_properties(d30, old=['lost_val'], new=['lost_vs_previous_m2'])

# --- Layer 45 ---
# new_vs_earlier = area(d45 \ union(d15, d30))
earlier_45 = vector_concat(d15, d30)
tmp_new_45 = vector_difference(d45, earlier_45)
tmp_new_45 = vector_measure(tmp_new_45, field='new_vs_earlier_m2', metric='area')
d45 = vector_join(d45, tmp_new_45, on=['minutes'], fields=['new_vs_earlier_m2'])

# lost_vs_previous = area(d30 \ d45)
tmp_lost_45 = vector_difference(d30, d45)
tmp_lost_45 = vector_measure(tmp_lost_45, field='lost_val', metric='area')
tmp_lost_45 = vector_set_property(tmp_lost_45, field='minutes', value=45)
d45 = vector_join(d45, tmp_lost_45, on=['minutes'], fields=['lost_val'])
d45 = vector_rename_properties(d45, old=['lost_val'], new=['lost_vs_previous_m2'])

# Concatenate all three rows into final output
result = vector_concat(vector_concat(d15, d30), d45)