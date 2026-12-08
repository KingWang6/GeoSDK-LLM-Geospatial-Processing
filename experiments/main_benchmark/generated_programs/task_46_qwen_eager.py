landuse = read_vector('landuse')
dem = read_raster('landuse_dem')

result = zonal_statistics_centers(dem, landuse, band='Elevation', statistics=['count', 'mean'], prefix='stat')

result = rename_vector_fields(result, old=['stat_count', 'stat_mean'], new=['cell_count', 'mean_elevation'])

result = select_fields(result, names=['source_id', 'landuse', 'cell_count', 'mean_elevation'])