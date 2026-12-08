dem = read_raster('tutorial_dem')
classified = reclassify_raster(dem, breaks=[1100], values=[0, 1])
polygons = polygonize_raster(classified, band='Elevation', code_field='elevation_class', area_field='area_m2')
result = polygons