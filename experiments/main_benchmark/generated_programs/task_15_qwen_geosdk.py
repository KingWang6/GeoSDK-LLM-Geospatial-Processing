may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask = geo.raster("mask_pair")

may_b3 = may.select("B3")
may_b8 = may.select("B8")
nov_b3 = nov.select("B3")
nov_b8 = nov.select("B8")
mask_band = mask.select("both_dates_valid_1")

may_sum = may_b3.add(may_b8)
may_diff = may_b3.subtract(may_b8)
may_valid = may_sum.abs().compare("gt", 1e-6)
may_ndwi = may_diff.divide(may_sum).mask(may_valid).mask(mask_band)

nov_sum = nov_b3.add(nov_b8)
nov_diff = nov_b3.subtract(nov_b8)
nov_valid = nov_sum.abs().compare("gt", 1e-6)
nov_ndwi = nov_diff.divide(nov_sum).mask(nov_valid).mask(mask_band)

delta_ndwi = nov_ndwi.subtract(may_ndwi)

cond_may = may_ndwi.compare("le", 0.1)
cond_nov = nov_ndwi.compare("gt", 0.1)
target = cond_may.multiply(cond_nov)

patches = target.components("B3", min_cells=8, values=delta_ndwi)
patches = patches.rename_properties(["mean_value"], ["mean_delta_ndwi"])
patches = patches.select_properties("patch_id", "pixel_count", "area_m2", "mean_delta_ndwi")

result = patches