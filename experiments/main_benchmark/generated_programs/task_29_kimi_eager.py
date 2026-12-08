dsm = read_raster('dsm_hs')

max7 = raster_focal(dsm, statistic='max', size=7)
min7 = raster_focal(dsm, statistic='min', size=7)
relief = subtract_rasters(max7, min7)

relief_class = reclassify_raster(
    relief,
    breaks=[100, 200],
    values=[1, 2, 3]
)

relief_class = rename_bands(relief_class, names=['relief_class_7'])

result = relief_class