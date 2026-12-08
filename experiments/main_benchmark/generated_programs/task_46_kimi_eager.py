landuse = read_vector('landuse')
dem = read_raster('landuse_dem')

stats = zonal_statistics_centers(
    dem,
    landuse,
    band='Elevation',
    statistics=['count', 'mean']
)

renamed = rename_vector_fields(
    stats,
    old=['stat_count', 'stat_mean'],
    new=['cell_count', 'mean_elevation']
)

result = select_fields(
    renamed,
    names=['source_id', 'landuse', 'cell_count', 'mean_elevation']
)