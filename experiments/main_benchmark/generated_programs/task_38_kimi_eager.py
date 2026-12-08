def process_region(image, region):
    elev_stats = raster_statistics(
        image,
        band='Elevation',
        statistics=['count', 'mean', 'p5', 'p50', 'p95'],
        prefix='elev'
    )

    slope = derive_terrain(image, metric='slope', band='Elevation', z_factor=1.0)
    slope = rename_bands(slope, names=['slope'])

    slope_stats = raster_statistics(
        slope,
        band='slope',
        statistics=['count', 'mean'],
        prefix='slope'
    )
    n_slope = int(slope_stats['slope_count'].iloc[0])

    lt5 = compare_raster(slope, scalar=5, predicate='lt')
    ge5 = compare_raster(slope, scalar=5, predicate='ge')
    lt15 = compare_raster(slope, scalar=15, predicate='lt')
    ge15 = compare_raster(slope, scalar=15, predicate='ge')
    lt30 = compare_raster(slope, scalar=30, predicate='lt')
    ge30 = compare_raster(slope, scalar=30, predicate='ge')
    le90 = compare_raster(slope, scalar=90, predicate='le')

    bin1 = divide_rasters(lt5, scalar=n_slope)
    bin2 = divide_rasters(multiply_rasters(ge5, lt15), scalar=n_slope)
    bin3 = divide_rasters(multiply_rasters(ge15, lt30), scalar=n_slope)
    bin4 = divide_rasters(multiply_rasters(ge30, le90), scalar=n_slope)

    r1 = raster_statistics(bin1, band='slope', statistics=['mean'], prefix='r1')
    r2 = raster_statistics(bin2, band='slope', statistics=['mean'], prefix='r2')
    r3 = raster_statistics(bin3, band='slope', statistics=['mean'], prefix='r3')
    r4 = raster_statistics(bin4, band='slope', statistics=['mean'], prefix='r4')

    t = table_set_property(elev_stats, field='key', value=1)
    t = table_join(
        t,
        table_set_property(slope_stats, field='key', value=1),
        on=['key'],
        fields=['slope_count', 'slope_mean']
    )
    t = table_join(t, table_set_property(r1, field='key', value=1), on=['key'], fields=['r1_mean'])
    t = table_join(t, table_set_property(r2, field='key', value=1), on=['key'], fields=['r2_mean'])
    t = table_join(t, table_set_property(r3, field='key', value=1), on=['key'], fields=['r3_mean'])
    t = table_join(t, table_set_property(r4, field='key', value=1), on=['key'], fields=['r4_mean'])

    t = table_set_property(t, field='region', value=region)
    t = table_rename_properties(
        t,
        old=[
            'elev_count', 'elev_mean', 'elev_p5', 'elev_p50', 'elev_p95',
            'slope_count', 'slope_mean',
            'r1_mean', 'r2_mean', 'r3_mean', 'r4_mean'
        ],
        new=[
            'n_elevation', 'elev_mean', 'elev_p5', 'elev_p50', 'elev_p95',
            'n_slope', 'slope_mean',
            'slope_ratio_1', 'slope_ratio_2', 'slope_ratio_3', 'slope_ratio_4'
        ]
    )
    t = table_select(
        t,
        by=[
            'region', 'n_elevation', 'elev_mean', 'elev_p5', 'elev_p50', 'elev_p95',
            'n_slope', 'slope_mean',
            'slope_ratio_1', 'slope_ratio_2', 'slope_ratio_3', 'slope_ratio_4'
        ]
    )
    return t


dsm_nj = read_raster('dsm_nj')
dsm_hs = read_raster('dsm_hs')

row_nj = process_region(dsm_nj, 'jiangning')
row_hs = process_region(dsm_hs, 'huangshan')

result = table_concat(row_nj, row_hs)