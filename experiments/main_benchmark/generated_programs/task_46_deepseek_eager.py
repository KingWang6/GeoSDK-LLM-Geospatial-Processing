landuse = read_vector('landuse')
landuse_dem = read_raster('landuse_dem')

zones = select_fields(landuse, names=['landuse'])
zones = vector_row_id(zones, field='source_id', start=1)

stats = zonal_statistics_centers(
    landuse_dem,
    zones,
    band='Elevation',
    statistics=['count', 'mean'],
    prefix='stat',
    all_touched=False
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