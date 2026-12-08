img = geo.raster("img_may")
mask = geo.raster("mask_may")
ndwi = img.normalized_difference("B3", "B8", "ndwi")
valid = mask.select("valid_1_invalid_0")
ndwi_masked = ndwi.mask(valid)
water = ndwi_masked.compare("gt", 0.1)
patches = water.components("ndwi", min_cells=5, values=ndwi_masked)
patches = patches.rename_properties(["mean_value"], ["mean_ndwi"])
result = patches