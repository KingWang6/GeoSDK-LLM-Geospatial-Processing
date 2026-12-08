metro = geo.vector("metro")
aoi = geo.vector("aoi_nj")
bus = geo.vector("bus_routes")
dsm = geo.raster("dsm_nj")

metro_utm = metro.reproject("EPSG:32650")
aoi_utm = aoi.reproject("EPSG:32650")
bus_utm = bus.reproject("EPSG:32650")

metro_in_aoi = metro_utm.spatial_filter(aoi_utm, "within")
metro_buffer = metro_in_aoi.buffer(400.0)
zone = metro_buffer.clip(aoi_utm)

bus_in_zone = bus_utm.spatial_filter(zone, "intersects")
bus_clipped = bus_in_zone.clip(zone)

sampled = bus_clipped.sample_lines(zone, 50.0)
sampled_with_height = dsm.sample(sampled, "Elevation", "height_m")
result = sampled_with_height.lag_difference("height_m", "delta_height_m", ["source_id", "part_id"], "chainage_m")