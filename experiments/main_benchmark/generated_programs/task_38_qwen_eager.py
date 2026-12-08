# Read input rasters
dsm_nj = read_raster('dsm_nj')
dsm_hs = read_raster('dsm_hs')

# === Jiangning ===
# Elevation statistics
elev_nj = raster_statistics(dsm_nj, band='Elevation', statistics=['count', 'mean', 'p5', 'p50', 'p95'], prefix='elev')
elev_nj = table_rename_properties(elev_nj, old=['elev_count'], new=['n_elevation'])

# Derive slope using 3x3 Horn gradient
slope_nj = derive_terrain(dsm_nj, metric='slope', band='Elevation')
slope_nj = rename_bands(slope_nj, names=['Slope'])

# Slope overall statistics
slope_stats_nj = raster_statistics(slope_nj, band='Slope', statistics=['count', 'mean'], prefix='slope')
slope_stats_nj = table_rename_properties(slope_stats_nj, old=['slope_count'], new=['n_slope'])

# Reclassify slope into 4 classes: [0,5)->1, [5,15)->2, [15,30)->3, [30,inf)->4
reclass_nj = reclassify_raster(slope_nj, breaks=[5, 15, 30], values=[1, 2, 3, 4])

# Count each class via compare + sum
c1_nj = compare_raster(reclass_nj, scalar=1, predicate='eq')
c1_stats_nj = raster_statistics(c1_nj, band='Slope', statistics=['sum'], prefix='c1')

c2_nj = compare_raster(reclass_nj, scalar=2, predicate='eq')
c2_stats_nj = raster_statistics(c2_nj, band='Slope', statistics=['sum'], prefix='c2')

c3_nj = compare_raster(reclass_nj, scalar=3, predicate='eq')
c3_stats_nj = raster_statistics(c3_nj, band='Slope', statistics=['sum'], prefix='c3')

c4_nj = compare_raster(reclass_nj, scalar=4, predicate='eq')
c4_stats_nj = raster_statistics(c4_nj, band='Slope', statistics=['sum'], prefix='c4')

# Add join key to all tables
elev_nj = table_set_property(elev_nj, field='key', value=1)
slope_stats_nj = table_set_property(slope_stats_nj, field='key', value=1)
c1_stats_nj = table_set_property(c1_stats_nj, field='key', value=1)
c2_stats_nj = table_set_property(c2_stats_nj, field='key', value=1)
c3_stats_nj = table_set_property(c3_stats_nj, field='key', value=1)
c4_stats_nj = table_set_property(c4_stats_nj, field='key', value=1)

# Join all statistics into one row
combined_nj = table_join(elev_nj, slope_stats_nj, on=['key'], fields=['n_slope', 'slope_mean'])
combined_nj = table_join(combined_nj, c1_stats_nj, on=['key'], fields=['c1_sum'])
combined_nj = table_join(combined_nj, c2_stats_nj, on=['key'], fields=['c2_sum'])
combined_nj = table_join(combined_nj, c3_stats_nj, on=['key'], fields=['c3_sum'])
combined_nj = table_join(combined_nj, c4_stats_nj, on=['key'], fields=['c4_sum'])

# Compute slope class ratios
combined_nj = table_calculate(combined_nj, field='slope_ratio_1', operation='divide', left='c1_sum', right='n_slope')
combined_nj = table_calculate(combined_nj, field='slope_ratio_2', operation='divide', left='c2_sum', right='n_slope')
combined_nj = table_calculate(combined_nj, field='slope_ratio_3', operation='divide', left='c3_sum', right='n_slope')
combined_nj = table_calculate(combined_nj, field='slope_ratio_4', operation='divide', left='c4_sum', right='n_slope')

# Set region and select required fields
combined_nj = table_set_property(combined_nj, field='region', value='jiangning')
combined_nj = table_select(combined_nj, by=['region', 'n_elevation', 'elev_mean', 'elev_p5', 'elev_p50', 'elev_p95', 'n_slope', 'slope_mean', 'slope_ratio_1', 'slope_ratio_2', 'slope_ratio_3', 'slope_ratio_4'])

# === Huangshan ===
elev_hs = raster_statistics(dsm_hs, band='Elevation', statistics=['count', 'mean', 'p5', 'p50', 'p95'], prefix='elev')
elev_hs = table_rename_properties(elev_hs, old=['elev_count'], new=['n_elevation'])

slope_hs = derive_terrain(dsm_hs, metric='slope', band='Elevation')
slope_hs = rename_bands(slope_hs, names=['Slope'])

slope_stats_hs = raster_statistics(slope_hs, band='Slope', statistics=['count', 'mean'], prefix='slope')
slope_stats_hs = table_rename_properties(slope_stats_hs, old=['slope_count'], new=['n_slope'])

reclass_hs = reclassify_raster(slope_hs, breaks=[5, 15, 30], values=[1, 2, 3, 4])

c1_hs = compare_raster(reclass_hs, scalar=1, predicate='eq')
c1_stats_hs = raster_statistics(c1_hs, band='Slope', statistics=['sum'], prefix='c1')

c2_hs = compare_raster(reclass_hs, scalar=2, predicate='eq')
c2_stats_hs = raster_statistics(c2_hs, band='Slope', statistics=['sum'], prefix='c2')

c3_hs = compare_raster(reclass_hs, scalar=3, predicate='eq')
c3_stats_hs = raster_statistics(c3_hs, band='Slope', statistics=['sum'], prefix='c3')

c4_hs = compare_raster(reclass_hs, scalar=4, predicate='eq')
c4_stats_hs = raster_statistics(c4_hs, band='Slope', statistics=['sum'], prefix='c4')

elev_hs = table_set_property(elev_hs, field='key', value=1)
slope_stats_hs = table_set_property(slope_stats_hs, field='key', value=1)
c1_stats_hs = table_set_property(c1_stats_hs, field='key', value=1)
c2_stats_hs = table_set_property(c2_stats_hs, field='key', value=1)
c3_stats_hs = table_set_property(c3_stats_hs, field='key', value=1)
c4_stats_hs = table_set_property(c4_stats_hs, field='key', value=1)

combined_hs = table_join(elev_hs, slope_stats_hs, on=['key'], fields=['n_slope', 'slope_mean'])
combined_hs = table_join(combined_hs, c1_stats_hs, on=['key'], fields=['c1_sum'])
combined_hs = table_join(combined_hs, c2_stats_hs, on=['key'], fields=['c2_sum'])
combined_hs = table_join(combined_hs, c3_stats_hs, on=['key'], fields=['c3_sum'])
combined_hs = table_join(combined_hs, c4_stats_hs, on=['key'], fields=['c4_sum'])

combined_hs = table_calculate(combined_hs, field='slope_ratio_1', operation='divide', left='c1_sum', right='n_slope')
combined_hs = table_calculate(combined_hs, field='slope_ratio_2', operation='divide', left='c2_sum', right='n_slope')
combined_hs = table_calculate(combined_hs, field='slope_ratio_3', operation='divide', left='c3_sum', right='n_slope')
combined_hs = table_calculate(combined_hs, field='slope_ratio_4', operation='divide', left='c4_sum', right='n_slope')

combined_hs = table_set_property(combined_hs, field='region', value='huangshan')
combined_hs = table_select(combined_hs, by=['region', 'n_elevation', 'elev_mean', 'elev_p5', 'elev_p50', 'elev_p95', 'n_slope', 'slope_mean', 'slope_ratio_1', 'slope_ratio_2', 'slope_ratio_3', 'slope_ratio_4'])

# Concatenate two rows into final result
result = table_concat(combined_nj, combined_hs)