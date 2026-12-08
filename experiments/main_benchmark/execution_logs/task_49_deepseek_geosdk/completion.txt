dem = geo.raster('terrain_dem')
slope = dem.terrain('slope', band='Elevation', z_factor=1.0)
slope_class = slope.reclassify([5.0, 15.0], [1.0, 2.0, 3.0])
result = slope_class.rename('slope_class')