may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask = geo.raster("mask_pair")

may_ndwi = may.select("B3", "B8").normalized_difference("B3", "B8", name="ndwi")
nov_ndwi = nov.select("B3", "B8").normalized_difference("B3", "B8", name="ndwi")

valid = mask.select("both_dates_valid_1")
may_ndwi = may_ndwi.mask(valid)
nov_ndwi = nov_ndwi.mask(valid)

water_may = may_ndwi.compare("gt", 0.1)
water_nov = nov_ndwi.compare("gt", 0.1)

gain_raw = water_nov.where(water_may, 0)
gain_raster = gain_raw.mask(gain_raw)

loss_raw = water_may.where(water_nov, 0)
loss_raster = loss_raw.mask(loss_raw)

persistent_raw = water_may.mask(water_nov)
persistent_raster = persistent_raw.mask(persistent_raw)

gain_poly = gain_raster.polygonize("ndwi")
gain_dissolved = gain_poly.dissolve()
gain_zonal = geo.zonal_statistics(gain_raster, gain_dissolved, "ndwi", ["count"])
gain_zonal = gain_zonal.set_property("category", "gain")
gain_zonal = gain_zonal.measure("area_m2", "area")
gain_zonal = gain_zonal.rename_properties(["stat_count"], ["pixel_count"])
gain_result = gain_zonal.select_properties("category", "pixel_count", "area_m2")

loss_poly = loss_raster.polygonize("ndwi")
loss_dissolved = loss_poly.dissolve()
loss_zonal = geo.zonal_statistics(loss_raster, loss_dissolved, "ndwi", ["count"])
loss_zonal = loss_zonal.set_property("category", "loss")
loss_zonal = loss_zonal.measure("area_m2", "area")
loss_zonal = loss_zonal.rename_properties(["stat_count"], ["pixel_count"])
loss_result = loss_zonal.select_properties("category", "pixel_count", "area_m2")

persistent_poly = persistent_raster.polygonize("ndwi")
persistent_dissolved = persistent_poly.dissolve()
persistent_zonal = geo.zonal_statistics(persistent_raster, persistent_dissolved, "ndwi", ["count"])
persistent_zonal = persistent_zonal.set_property("category", "persistent")
persistent_zonal = persistent_zonal.measure("area_m2", "area")
persistent_zonal = persistent_zonal.rename_properties(["stat_count"], ["pixel_count"])
persistent_result = persistent_zonal.select_properties("category", "pixel_count", "area_m2")

result = gain_result.concat(loss_result).concat(persistent_result)