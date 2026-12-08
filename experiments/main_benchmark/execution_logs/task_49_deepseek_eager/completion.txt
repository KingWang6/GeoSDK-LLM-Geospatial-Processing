terrain = read_raster('terrain_dem')
slope = derive_terrain(terrain, metric='slope', band='Elevation', z_factor=1.0)
slope_class = reclassify_raster(slope, breaks=[5, 15], values=[1, 2, 3])
result = rename_bands(slope_class, names=['slope_class'])