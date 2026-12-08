dem = read_raster('tutorial_dem')
classified = compare_raster(dem, scalar=1100, predicate='ge')
classified = rename_bands(classified, names=['elevation_class'])
polygons = polygonize_raster(
    classified,
    band='elevation_class',
    code_field='elevation_class',
    area_field='area_m2'
)
polygons = vector_complete(
    polygons,
    field='elevation_class',
    values=[0, 1],
    zero_fields=['pixel_count', 'area_m2']
)
result = select_fields(
    polygons,
    names=['elevation_class', 'pixel_count', 'area_m2']
)