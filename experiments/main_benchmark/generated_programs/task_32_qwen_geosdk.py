img_may = geo.raster("img_may")
img_nov = geo.raster("img_nov")
mask_pair = geo.raster("mask_pair")
aoi_nj = geo.vector("aoi_nj")
bus_routes = geo.vector("bus_routes")

aoi_nj = aoi_nj.reproject("EPSG:32650")
bus_routes = bus_routes.reproject("EPSG:32650")

bus_clipped = bus_routes.clip(aoi_nj)
bus_clipped = bus_clipped.measure("length", "length")
bus_clipped = bus_clipped.filter("length", "gt", 0)

bus_buffer = bus_clipped.buffer(50.0)
bus_zones = bus_buffer.clip(aoi_nj)

ndvi_may = img_may.normalized_difference("B8", "B4", "ndvi")
ndvi_nov = img_nov.normalized_difference("B8", "B4", "ndvi")
delta_ndvi = ndvi_nov.subtract(ndvi_may)

mask_band = mask_pair.select("both_dates_valid_1")
valid_delta = delta_ndvi.mask(mask_band)
decrease_indicator = valid_delta.compare("le", -0.2)

pair_stats = geo.zonal_statistics_centers(valid_delta, bus_zones, "ndvi", ["count"], prefix="pair")
dec_stats = geo.zonal_statistics_centers(decrease_indicator, bus_zones, "ndvi", ["sum"], prefix="dec")

bus_clipped = bus_clipped.join(pair_stats, ["source_id"], ["pair_count"])
bus_clipped = bus_clipped.join(dec_stats, ["source_id"], ["dec_sum"])
bus_clipped = bus_clipped.rename_properties(["pair_count", "dec_sum"], ["n_pair", "n_decrease"])
bus_clipped = bus_clipped.calculate("decrease_ratio", "divide", "n_decrease", "n_pair")

result = bus_clipped.select_properties("source_id", "n_pair", "n_decrease", "decrease_ratio")