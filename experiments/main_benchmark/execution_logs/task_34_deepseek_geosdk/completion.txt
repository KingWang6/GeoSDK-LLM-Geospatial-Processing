may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask_r = geo.raster("mask_pair")

may_b3 = may.select("B3")
may_b8 = may.select("B8")
nov_b3 = nov.select("B3")
nov_b8 = nov.select("B8")

may_den = may_b3.add(may_b8)
may_num = may_b3.subtract(may_b8)
nov_den = nov_b3.add(nov_b8)
nov_num = nov_b3.subtract(nov_b8)

may_den_abs = may_den.abs()
nov_den_abs = nov_den.abs()
may_den_ok = may_den_abs.compare("gt", 0.000001)
nov_den_ok = nov_den_abs.compare("gt", 0.000001)

mask_band = mask_r.select("both_dates_valid_1")
valid_both = mask_band.compare("eq", 1)

common_product1 = valid_both.multiply(may_den_ok)
common_product2 = common_product1.multiply(nov_den_ok)
common_cond = common_product2.compare("gt", 0.5)

may_ndwi_raw = may_num.divide(may_den)
nov_ndwi_raw = nov_num.divide(nov_den)
may_ndwi = may_ndwi_raw.mask(common_cond)
nov_ndwi = nov_ndwi_raw.mask(common_cond)

may_water = may_ndwi.compare("gt", 0.1)
nov_water = nov_ndwi.compare("gt", 0.1)

nov_weighted = nov_water.multiply(2)
code = nov_weighted.add(may_water)
keep = code.compare("gt", 0)
cat_code = code.mask(keep)
cat_labels = cat_code.rename("water_category")

water_poly = cat_labels.polygonize(band="water_category")

loss = water_poly.filter("code", "eq", 1)
loss_cat = loss.set_property("category", "loss")
gain = water_poly.filter("code", "eq", 2)
gain_cat = gain.set_property("category", "gain")
persistent = water_poly.filter("code", "eq", 3)
persistent_cat = persistent.set_property("category", "persistent")

combined1 = loss_cat.concat(gain_cat)
combined = combined1.concat(persistent_cat)

dissolved = combined.dissolve(by=["category"])
measured = dissolved.measure("area_m2", "area")
counted = measured.calculate("pixel_count", "divide", "area_m2", 100.0)
completed = counted.complete("category", ["gain", "loss", "persistent"], zero_fields=["pixel_count", "area_m2"])

result = completed