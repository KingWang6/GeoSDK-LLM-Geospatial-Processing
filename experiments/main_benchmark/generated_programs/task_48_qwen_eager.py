image = read_raster('landuse_dem')
focal_max = raster_focal(image, statistic='max', size=5)
focal_min = raster_focal(image, statistic='min', size=5)
relief = subtract_rasters(focal_max, focal_min)
relief_class = reclassify_raster(relief, breaks=[50, 150], values=[1, 2, 3])
relief_class = rename_bands(relief_class, names=['relief_class'])
result = relief_class