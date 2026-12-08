dem = read_raster('landuse_dem')
landuse = read_vector('landuse')

focal_max = raster_focal(dem, statistic='max', size=3)
focal_min = raster_focal(dem, statistic='min', size=3)

relief = subtract_rasters(focal_max, focal_min)
relief = rename_bands(relief, names=['relief'])

stats = zonal_statistics_centers(
    relief,
    landuse,
    band='relief',
    statistics=['count', 'mean'],
    prefix='relief'
)

stats = rename_vector_fields(
    stats,
    old=['relief_count', 'relief_mean'],
    new=['relief_count', 'mean_relief_m']
)

result = select_fields(
    stats,
    names=['source_id', 'landuse', 'relief_count', 'mean_relief_m']
)