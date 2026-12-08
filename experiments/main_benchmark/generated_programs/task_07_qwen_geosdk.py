r15 = geo.vector("reach15").reproject("EPSG:32650")
r30 = geo.vector("reach30").reproject("EPSG:32650")
r45 = geo.vector("reach45").reproject("EPSG:32650")

d15 = r15.dissolve()
d30 = r30.dissolve()
d45 = r45.dissolve()

new30 = d30.difference(d15).measure("new_vs_earlier_m2", "area")
earlier_union = d15.concat(d30).dissolve()
new45 = d45.difference(earlier_union).measure("new_vs_earlier_m2", "area")

lost30 = d15.difference(d30).measure("lost_vs_previous_m2", "area")
lost45 = d30.difference(d45).measure("lost_vs_previous_m2", "area")

d15 = d15.measure("area_m2", "area")
d30 = d30.measure("area_m2", "area")
d45 = d45.measure("area_m2", "area")

d15 = d15.set_property("minutes", 15)
d15 = d15.calculate("new_vs_earlier_m2", "add", "area_m2", 0)
d15 = d15.set_property("lost_vs_previous_m2", 0)

d30 = d30.set_property("minutes", 30)
d30 = d30.join(new30, on=[], fields=["new_vs_earlier_m2"])
d30 = d30.join(lost30, on=[], fields=["lost_vs_previous_m2"])

d45 = d45.set_property("minutes", 45)
d45 = d45.join(new45, on=[], fields=["new_vs_earlier_m2"])
d45 = d45.join(lost45, on=[], fields=["lost_vs_previous_m2"])

result = d15.concat(d30).concat(d45)
result = result.select_properties("minutes", "area_m2", "new_vs_earlier_m2", "lost_vs_previous_m2")