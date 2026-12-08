r15 = geo.vector("reach15").reproject("EPSG:32650")
r30 = geo.vector("reach30").reproject("EPSG:32650")
r45 = geo.vector("reach45").reproject("EPSG:32650")
bus = geo.vector("bus_routes").reproject("EPSG:32650")

a15 = r15.dissolve()
a30 = r30.dissolve()
a45 = r45.dissolve()

band15 = a15
band30 = a30.difference(a15)
band45 = a45.difference(a15).difference(a30)

clip15 = bus.clip(band15).measure("inside_length_m", "length").filter("inside_length_m", "gt", 0).set_property("band_id", 15)
clip30 = bus.clip(band30).measure("inside_length_m", "length").filter("inside_length_m", "gt", 0).set_property("band_id", 30)
clip45 = bus.clip(band45).measure("inside_length_m", "length").filter("inside_length_m", "gt", 0).set_property("band_id", 45)

result = clip15.concat(clip30).concat(clip45)