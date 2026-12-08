may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask = geo.raster("mask_pair")
aoi = geo.vector("aoi_nj")
bus = geo.vector("bus_routes")

aoi_utm = aoi.reproject("EPSG:32650")
bus_utm = bus.reproject("EPSG:32650")

bus_clipped = bus_utm.clip(aoi_utm)
bus_dissolved = bus_clipped.dissolve(["source_id"])
bus_measured = bus_dissolved.measure("inside_length_m", "length")
bus_filtered = bus_measured.filter("inside_length_m", "gt", 0)

bus_buffered = bus_filtered.buffer(50.0)
bus_buffer_dissolved = bus_buffered.dissolve(["source_id"])
corridor = bus_buffer_dissolved.clip(aoi_utm)
corridor = corridor.measure("corridor_m2", "area")

b8_may = may.select("B8")
b4_may = may.select("B4")
b8_nov = nov.select("B8")
b4_nov = nov.select("B4")

denom_may = b8_may.add(b4_may)
denom_nov = b8_nov.add(b4_nov)

ndvi_may = b8_may.subtract(b4_may).divide(denom_may)
ndvi_nov = b8_nov.subtract(b4_nov).divide(denom_nov)

abs_denom_may = denom_may.abs()
abs_denom_nov = denom_nov.abs()
valid_denom_may = abs_denom_may.compare("gt", 1e-6)
valid_denom_nov = abs_denom_nov.compare("gt", 1e-6)

ndvi_may = ndvi_may.mask(valid_denom_may)
ndvi_nov = ndvi_nov.mask(valid_denom_nov)

mask_band = mask.select("both_dates_valid_1")
ndvi_may = ndvi_may.mask(mask_band)
ndvi_nov = ndvi_nov.mask(mask_band)

delta = ndvi_nov.subtract(ndvi_may)

ndvi_stack = ndvi_may.rename("ndvi_may").stack(ndvi_nov.rename("ndvi_nov")).stack(delta.rename("delta_ndvi"))

z_may = geo.zonal_statistics_centers(ndvi_stack, corridor, band="ndvi_may", statistics=["mean"], prefix="may")
z_nov = geo.zonal_statistics_centers(ndvi_stack, corridor, band="ndvi_nov", statistics=["mean"], prefix="nov")
z_delta = geo.zonal_statistics_centers(ndvi_stack, corridor, band="delta_ndvi", statistics=["mean", "count"], prefix="delta")

z_nov_sel = z_nov.select_properties("source_id", "nov_mean")
z_delta_sel = z_delta.select_properties("source_id", "delta_mean", "delta_count")

z_combined = z_may.join(z_nov_sel, on=["source_id"], fields=["nov_mean"])
z_combined = z_combined.join(z_delta_sel, on=["source_id"], fields=["delta_mean", "delta_count"])
z_combined = z_combined.rename_properties(["delta_count"], ["n_pair"])

bus_final = bus_filtered.join(z_combined, on=["source_id"], fields=["corridor_m2", "may_mean", "nov_mean", "delta_mean", "n_pair"])

result = bus_final