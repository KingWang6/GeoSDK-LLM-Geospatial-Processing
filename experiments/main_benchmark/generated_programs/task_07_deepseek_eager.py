r15 = read_vector("reach15")
r30 = read_vector("reach30")
r45 = read_vector("reach45")

p15 = vector_dissolve(reproject_vector(r15, crs="EPSG:32650"))
p30 = vector_dissolve(reproject_vector(r30, crs="EPSG:32650"))
p45 = vector_dissolve(reproject_vector(r45, crs="EPSG:32650"))

v15 = vector_set_property(p15, field="minutes", value=15)
v15 = vector_measure(v15, field="area_m2", metric="area")
v15 = vector_calculate(
    v15,
    field="new_vs_earlier_m2",
    operation="add",
    left="area_m2",
    right=0,
)
v15 = vector_set_property(v15, field="lost_vs_previous_m2", value=0)
v15_out = select_fields(
    v15,
    names=["minutes", "area_m2", "new_vs_earlier_m2", "lost_vs_previous_m2"],
)

v30 = vector_set_property(p30, field="minutes", value=30)
v30 = vector_measure(v30, field="area_m2", metric="area")

new30 = vector_difference(p30, p15)
new30 = vector_measure(new30, field="new_vs_earlier_m2", metric="area")
new30 = vector_set_property(new30, field="join_key", value=30)

v30 = vector_set_property(v30, field="join_key", value=30)
v30 = vector_join(
    v30,
    new30,
    on=["join_key"],
    fields=["new_vs_earlier_m2"],
)

lost30 = vector_difference(p15, p30)
lost30 = vector_measure(lost30, field="lost_vs_previous_m2", metric="area")
lost30 = vector_set_property(lost30, field="join_key", value=30)

v30 = vector_join(
    v30,
    lost30,
    on=["join_key"],
    fields=["lost_vs_previous_m2"],
)
v30_out = select_fields(
    v30,
    names=["minutes", "area_m2", "new_vs_earlier_m2", "lost_vs_previous_m2"],
)

v45 = vector_set_property(p45, field="minutes", value=45)
v45 = vector_measure(v45, field="area_m2", metric="area")

earlier45 = vector_dissolve(vector_concat(p15, p30))

new45 = vector_difference(p45, earlier45)
new45 = vector_measure(new45, field="new_vs_earlier_m2", metric="area")
new45 = vector_set_property(new45, field="join_key", value=45)

v45 = vector_set_property(v45, field="join_key", value=45)
v45 = vector_join(
    v45,
    new45,
    on=["join_key"],
    fields=["new_vs_earlier_m2"],
)

lost45 = vector_difference(p30, p45)
lost45 = vector_measure(lost45, field="lost_vs_previous_m2", metric="area")
lost45 = vector_set_property(lost45, field="join_key", value=45)

v45 = vector_join(
    v45,
    lost45,
    on=["join_key"],
    fields=["lost_vs_previous_m2"],
)
v45_out = select_fields(
    v45,
    names=["minutes", "area_m2", "new_vs_earlier_m2", "lost_vs_previous_m2"],
)

result = vector_concat(vector_concat(v15_out, v30_out), v45_out)