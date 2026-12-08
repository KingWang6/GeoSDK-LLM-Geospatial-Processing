dsm = geo.raster("dsm_nj")
img_may = geo.raster("img_may")
img_nov = geo.raster("img_nov")
mask_pair = geo.raster("mask_pair")

mask_band = mask_pair.select("both_dates_valid_1")
img_may_m = img_may.mask(mask_band)
img_nov_m = img_nov.mask(mask_band)

b8_may = img_may_m.select("B8")
b4_may = img_may_m.select("B4")
b8_nov = img_nov_m.select("B8")
b4_nov = img_nov_m.select("B4")

denom_may = b8_may.add(b4_may)
denom_nov = b8_nov.add(b4_nov)

valid_d_may = denom_may.abs().compare("gt", 1e-6)
valid_d_nov = denom_nov.abs().compare("gt", 1e-6)
both_valid = valid_d_may.multiply(valid_d_nov)

num_may = b8_may.subtract(b4_may)
num_nov = b8_nov.subtract(b4_nov)
ndvi_may = num_may.divide(denom_may)
ndvi_nov = num_nov.divide(denom_nov)

ndvi_may = ndvi_may.mask(both_valid)
ndvi_nov = ndvi_nov.mask(both_valid)

ndvi_may = ndvi_may.rename("ndvi_may")
ndvi_nov = ndvi_nov.rename("ndvi_nov")

ndvi_may_30 = ndvi_may.aggregate(3, 5)
ndvi_nov_30 = ndvi_nov.aggregate(3, 5)

delta_30 = ndvi_nov_30.subtract(ndvi_may_30)
delta_30 = delta_30.rename("delta_ndvi")

elev = dsm.select("Elevation").reclassify([50, 100, 150], [1, 2, 3, 4])
elev = elev.rename("elev_band")
zones = elev.polygonize("elev_band", code_field="elev_band")
zones = zones.complete("elev_band", [1, 2, 3, 4], zero_fields=["pixel_count"])

stats_may = geo.zonal_statistics(ndvi_may_30, zones, "ndvi_may", ["count", "mean"], prefix="may")
stats_nov = geo.zonal_statistics(ndvi_nov_30, zones, "ndvi_nov", ["count", "mean"], prefix="nov")
stats_delta = geo.zonal_statistics(delta_30, zones, "delta_ndvi", ["mean"], prefix="delta")

combined = stats_may.join(stats_nov, on=["elev_band"], fields=["nov_count", "nov_mean"])
combined = combined.join(stats_delta, on=["elev_band"], fields=["delta_mean"])

combined = combined.select_properties("elev_band", "pixel_count", "may_count", "may_mean", "nov_mean", "delta_mean")
combined = combined.rename_properties(["pixel_count", "may_count", "may_mean", "nov_mean", "delta_mean"], ["n_dsm", "n_pair30", "may_ndvi_mean", "nov_ndvi_mean", "delta_ndvi_mean"])

result = combined