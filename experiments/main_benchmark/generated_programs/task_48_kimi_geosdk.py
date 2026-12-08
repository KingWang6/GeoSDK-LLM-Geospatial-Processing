dem = geo.raster('landuse_dem')
elev = dem.select('Elevation')
max5 = elev.focal('max', 5)
min5 = elev.focal('min', 5)
relief = max5.subtract(min5)
relief_class = relief.reclassify(breaks=[50, 150], values=[1, 2, 3]).rename('relief_class')
result = relief_class