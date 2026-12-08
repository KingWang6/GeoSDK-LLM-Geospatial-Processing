bus_routes = geo.vector("bus_routes")
aoi_nj = geo.vector("aoi_nj")
dsm_nj = geo.raster("dsm_nj")
bus_routes_utm = bus_routes.reproject("EPSG:32650")
aoi_nj_utm = aoi_nj.reproject("EPSG:32650")
sample_points = bus_routes_utm.sample_lines(aoi_nj_utm, 30, id_field="source_id")
sample_points_height = dsm_nj.sample(sample_points, band="Elevation", field="height_m")
sample_points_delta = sample_points_height.lag_difference(field="height_m", output="delta_height_m", by=["source_id", "part_id"], order="chainage_m")
result = sample_points_delta
