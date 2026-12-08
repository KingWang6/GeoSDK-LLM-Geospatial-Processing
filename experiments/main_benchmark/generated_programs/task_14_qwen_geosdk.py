may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask = geo.raster("mask_pair")

may_b4 = may.select("B4")
may_b8 = may.select("B8")
nov_b4 = nov.select("B4")
nov_b8 = nov.select("B8")
mask_band = mask.select("both_dates_valid_1")

may_num = may_b8.subtract(may_b4)
may_den = may_b8.add(may_b4)
may_den_abs = may_den.abs()
may_valid = may_den_abs.compare("gt", 1e-6)
ndvi_may = may_num.divide(may_den)
ndvi_may = ndvi_may.mask(may_valid)

nov_num = nov_b8.subtract(nov_b4)
nov_den = nov_b8.add(nov_b4)
nov_den_abs = nov_den.abs()
nov_valid = nov_den_abs.compare("gt", 1e-6)
ndvi_nov = nov_num.divide(nov_den)
ndvi_nov = ndvi_nov.mask(nov_valid)

delta_ndvi = ndvi_nov.subtract(ndvi_may)
delta_ndvi = delta_ndvi.mask(mask_band)

target = delta_ndvi.compare("le", -0.15)

patches = target.components("B8", min_cells=20, values=delta_ndvi)

patches = patches.rename_properties(["mean_value"], ["mean_delta_ndvi"])

result = patches