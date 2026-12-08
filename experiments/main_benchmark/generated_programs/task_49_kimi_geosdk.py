dem = geo.raster('terrain_dem')
slope = dem.terrain('slope', band='Elevation')
slope_class = slope.reclassify([5, 15], [1, 2, 3])
result = slope_class.rename('slope_class')