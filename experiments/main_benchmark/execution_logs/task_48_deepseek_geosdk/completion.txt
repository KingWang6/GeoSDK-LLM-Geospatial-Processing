dem = geo.raster('landuse_dem')
elevation = dem.select('Elevation')
focal_max = elevation.focal('max', 5)
focal_min = elevation.focal('min', 5)
relief = focal_max.subtract(focal_min)
relief_class = relief.reclassify([50, 150], [1, 2, 3]).rename('relief_class')
result = relief_class