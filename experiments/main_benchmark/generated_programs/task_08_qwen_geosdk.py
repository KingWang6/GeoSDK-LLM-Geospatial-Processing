bus = geo.vector("bus_stops")
r15 = geo.vector("reach15")
r30 = geo.vector("reach30")
r45 = geo.vector("reach45")

bus = bus.reproject("EPSG:32650")
r15 = r15.reproject("EPSG:32650")
r30 = r30.reproject("EPSG:32650")
r45 = r45.reproject("EPSG:32650")

r15_d = r15.dissolve()
r30_d = r30.dissolve()
r45_d = r45.dissolve()

r15_d = r15_d.set_property("minutes", 15)
r30_d = r30_d.set_property("minutes", 30)
r45_d = r45_d.set_property("minutes", 45)

r15_d = r15_d.spatial_count(bus, "bus_records")
r30_d = r30_d.spatial_count(bus, "bus_records")
r45_d = r45_d.spatial_count(bus, "bus_records")

r15_d = r15_d.spatial_count(bus, "bus_unique_xy", unique_by="xy_id")
r30_d = r30_d.spatial_count(bus, "bus_unique_xy", unique_by="xy_id")
r45_d = r45_d.spatial_count(bus, "bus_unique_xy", unique_by="xy_id")

r15_d = r15_d.calculate("new_unique_xy", "add", "bus_unique_xy", 0)

pts30 = bus.spatial_filter(r30_d, "intersects")
new_pts30 = pts30.spatial_filter(r15_d, "disjoint")
r30_d = r30_d.spatial_count(new_pts30, "new_unique_xy", unique_by="xy_id")

pts45 = bus.spatial_filter(r45_d, "intersects")
earlier = r15_d.concat(r30_d)
new_pts45 = pts45.spatial_filter(earlier, "disjoint")
r45_d = r45_d.spatial_count(new_pts45, "new_unique_xy", unique_by="xy_id")

result = r15_d.concat(r30_d)
result = result.concat(r45_d)