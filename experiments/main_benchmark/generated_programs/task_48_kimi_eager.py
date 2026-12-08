dem = read_raster('landuse_dem')

# 5×5 focal maximum and minimum; incomplete windows become NoData automatically
focal_max = raster_focal(dem, statistic='max', size=5)
focal_min = raster_focal(dem, statistic='min', size=5)

# Local relief = max - min
relief = subtract_rasters(focal_max, focal_min)

# Classify: <50 -> 1, [50,150) -> 2, >=150 -> 3
relief_class = reclassify_raster(
    relief,
    breaks=[50, 150],
    values=[1, 2, 3]
)

# Rename the single band to the required output name
result = rename_bands(relief_class, names=['relief_class'])