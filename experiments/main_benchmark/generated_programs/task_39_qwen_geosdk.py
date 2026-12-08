bus = geo.vector("bus_routes")
aoi = geo.vector("aoi_nj")
dsm = geo.raster("dsm_nj")

bus_utm = bus.reproject("EPSG:32650")
aoi_utm = aoi.reproject("EPSG:32650")

samples = bus_utm.sample_lines(aoi_utm, 30.0)

sampled = dsm.sample(samples, band="Elevation", field="height_m")

result = sampled.lag_difference("height_m", "delta_height_m", ["source_id", "part_id"], "chainage_m")