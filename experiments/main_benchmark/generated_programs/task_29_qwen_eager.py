image = read_raster('dsm_hs')

# Compute focal max and min with 7x7 window
# Outer 3 pixels and any window containing NoData become invalid automatically
focal_max = raster_focal(image, statistic='max', size=7)
focal_min = raster_focal(image, statistic='min', size=7)

# Local relief = max - min
relief = subtract_rasters(focal_max, focal_min)

# Reclassify: <100 → 1, [100,200) → 2, >=200 → 3
relief_class = reclassify_raster(relief, breaks=[100, 200], values=[1, 2, 3])

# Rename band to required output name
result = rename_bands(relief_class, names=['relief_class_7'])