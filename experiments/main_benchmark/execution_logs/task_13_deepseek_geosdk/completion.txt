may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask_pair = geo.raster("mask_pair")

may_b8 = may.select("B8")
may_b4 = may.select("B4")
nov_b8 = nov.select("B8")
nov_b4 = nov.select("B4")

may_denom = may_b8.add(may_b4)
nov_denom = nov_b8.add(nov_b4)

may_denom_valid = may_denom.abs().compare("gt", 0.000001)
nov_denom_valid = nov_denom.abs().compare("gt", 0.000001)

may_ndvi_raw = may.normalized_difference("B8", "B4", "ndvi_may")
nov_ndvi_raw = nov.normalized_difference("B8", "B4", "ndvi_nov")

may_ndvi = may_ndvi_raw.mask(may_denom_valid)
nov_ndvi = nov_ndvi_raw.mask(nov_denom_valid)

delta_ndvi = nov_ndvi.subtract(may_ndvi)
delta_ndvi = delta_ndvi.rename("delta_ndvi")

may_ge = may_ndvi.compare("ge", 0.4)
nov_ge = nov_ndvi.compare("ge", 0.4)
mask_one = mask_pair.compare("eq", 1)

candidate = may_ge.multiply(nov_ge).multiply(mask_one)
candidate = candidate.rename("candidate")

patches = candidate.components("candidate", min_cells=20, values=delta_ndvi)
patches = patches.rename_properties(["mean_value"], ["mean_delta_ndvi"])

result = patches.select_properties("patch_id", "pixel_count", "area_m2", "mean_delta_ndvi")