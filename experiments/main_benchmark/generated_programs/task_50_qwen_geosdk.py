dem = geo.raster("tutorial_dem")
classified = dem.reclassify([1100], [0, 1])
result = classified.polygonize("Elevation", code_field="elevation_class", area_field="area_m2")