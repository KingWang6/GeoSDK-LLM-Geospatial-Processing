dsm = read_raster('dsm_hs')

focal_max = raster_focal(dsm, statistic='max', size=7)
focal_min = raster_focal(dsm, statistic='min', size=7)

relief = subtract_rasters(focal_max, focal_min)

relief_class = reclassify_raster(
    relief,
    breaks=[100, 200],
    values=[1, 2, 3]
)

result = rename_bands(relief_class, names=['relief_class_7'])