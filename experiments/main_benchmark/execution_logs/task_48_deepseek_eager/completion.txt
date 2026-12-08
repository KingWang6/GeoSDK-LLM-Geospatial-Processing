dem = read_raster('landuse_dem')

local_max = raster_focal(dem, statistic='max', size=5)
local_min = raster_focal(dem, statistic='min', size=5)

relief = subtract_rasters(local_max, local_min)

relief_class = reclassify_raster(relief, breaks=[50, 150], values=[1, 2, 3])
relief_class = rename_bands(relief_class, names=['relief_class'])

result = relief_class