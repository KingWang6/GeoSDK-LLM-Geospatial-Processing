# Load the three reach datasets
reach15 = read_vector('reach15')
reach30 = read_vector('reach30')
reach45 = read_vector('reach45')

# Reproject to EPSG:32650 for metric area calculations
r15 = reproject_vector(reach15, crs='EPSG:32650')
r30 = reproject_vector(reach30, crs='EPSG:32650')
r45 = reproject_vector(reach45, crs='EPSG:32650')

# Dissolve each label into a single fused geometry
d15 = vector_dissolve(r15)
d30 = vector_dissolve(r30)
d45 = vector_dissolve(r45)

# Measure total area of each fused geometry
d15 = vector_measure(d15, field='area_m2', metric='area')
d30 = vector_measure(d30, field='area_m2', metric='area')
d45 = vector_measure(d45, field='area_m2', metric='area')

# ----- 15 minutes -----
row15 = vector_set_property(d15, field='minutes', value=15)
row15 = vector_calculate(row15, field='new_vs_earlier_m2',
                        operation='subtract', left='area_m2', right=0)
row15 = vector_set_property(row15, field='lost_vs_previous_m2', value=0)
row15 = select_fields(row15, names=['minutes', 'area_m2',
                                    'new_vs_earlier_m2', 'lost_vs_previous_m2'])

# ----- 30 minutes -----
row30 = vector_set_property(d30, field='minutes', value=30)
# New area vs earlier (15) union
row30 = vector_overlap_area(row30, d15, field='overlap_m2')
row30 = vector_calculate(row30, field='new_vs_earlier_m2',
                        operation='subtract', left='area_m2', right='overlap_m2')
# Lost area from previous label (15) not covered by 30
lost30 = vector_overlap_area(d15, row30, field='overlap_m2')
lost30 = vector_calculate(lost30, field='lost_vs_previous_m2',
                         operation='subtract', left='area_m2', right='overlap_m2')
lost30 = vector_set_property(lost30, field='minutes', value=30)
lost30 = select_fields(lost30, names=['minutes', 'lost_vs_previous_m2'])
row30 = vector_join(row30, lost30, on=['minutes'], fields=['lost_vs_previous_m2'])
row30 = select_fields(row30, names=['minutes', 'area_m2',
                                    'new_vs_earlier_m2', 'lost_vs_previous_m2'])

# ----- 45 minutes -----
row45 = vector_set_property(d45, field='minutes', value=45)
# New area vs earlier (15 + 30) union
earlier = vector_concat(d15, d30)
row45 = vector_overlap_area(row45, earlier, field='overlap_m2')
row45 = vector_calculate(row45, field='new_vs_earlier_m2',
                        operation='subtract', left='area_m2', right='overlap_m2')
# Lost area from previous label (30) not covered by 45
lost45 = vector_overlap_area(d30, row45, field='overlap_m2')
lost45 = vector_calculate(lost45, field='lost_vs_previous_m2',
                         operation='subtract', left='area_m2', right='overlap_m2')
lost45 = vector_set_property(lost45, field='minutes', value=45)
lost45 = select_fields(lost45, names=['minutes', 'lost_vs_previous_m2'])
row45 = vector_join(row45, lost45, on=['minutes'], fields=['lost_vs_previous_m2'])
row45 = select_fields(row45, names=['minutes', 'area_m2',
                                    'new_vs_earlier_m2', 'lost_vs_previous_m2'])

# Combine rows in 15 -> 30 -> 45 order
result = vector_concat(vector_concat(row15, row30), row45)