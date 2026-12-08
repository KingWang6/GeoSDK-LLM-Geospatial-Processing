def class_lt_count(slope, threshold, prefix):
    cond = compare_raster(slope, scalar=threshold, predicate='lt')
    masked = mask_raster(slope, cond)
    named = rename_bands(masked, names=['slope'])
    return raster_statistics(named, band='slope', statistics=['count'], prefix=prefix)


def class_between_count(slope, lower, upper, prefix, upper_inclusive=False):
    cond_lower = compare_raster(slope, scalar=lower, predicate='ge')
    cond_lower = rename_bands(cond_lower, names=['lower'])
    upper_predicate = 'le' if upper_inclusive else 'lt'
    cond_upper = compare_raster(slope, scalar=upper, predicate=upper_predicate)
    cond_upper = rename_bands(cond_upper, names=['upper'])
    cond = multiply_rasters(cond_lower, cond_upper)
    masked = mask_raster(slope, cond)
    named = rename_bands(masked, names=['slope'])
    return raster_statistics(named, band='slope', statistics=['count'], prefix=prefix)


def build_region(resource_id, region_name):
    elev = read_raster(resource_id)

    elev_stats = raster_statistics(
        elev,
        band='Elevation',
        statistics=['count', 'mean', 'p5', 'p50', 'p95'],
        prefix='elev'
    )
    elev_stats = table_rename_properties(
        elev_stats,
        old=['elev_count'],
        new=['n_elevation']
    )

    slope = derive_terrain(elev, metric='slope', band='Elevation', z_factor=1.0)
    slope = rename_bands(slope, names=['slope'])

    slope_stats = raster_statistics(
        slope,
        band='slope',
        statistics=['count', 'mean'],
        prefix='slope'
    )
    slope_stats = table_rename_properties(
        slope_stats,
        old=['slope_count'],
        new=['n_slope']
    )

    combined = table_join(
        elev_stats,
        slope_stats,
        on=[],
        fields=['n_slope', 'slope_mean']
    )
    combined = table_set_property(combined, field='region', value=region_name)

    c1 = class_lt_count(slope, 5, 'c1')
    c1 = table_rename_properties(c1, old=['c1_count'], new=['class1_count'])
    combined = table_join(combined, c1, on=[], fields=['class1_count'])
    combined = table_calculate(
        combined,
        field='slope_ratio_1',
        operation='divide',
        left='class1_count',
        right='n_slope'
    )

    c2 = class_between_count(slope, 5, 15, 'c2', upper_inclusive=False)
    c2 = table_rename_properties(c2, old=['c2_count'], new=['class2_count'])
    combined = table_join(combined, c2, on=[], fields=['class2_count'])
    combined = table_calculate(
        combined,
        field='slope_ratio_2',
        operation='divide',
        left='class2_count',
        right='n_slope'
    )

    c3 = class_between_count(slope, 15, 30, 'c3', upper_inclusive=False)
    c3 = table_rename_properties(c3, old=['c3_count'], new=['class3_count'])
    combined = table_join(combined, c3, on=[], fields=['class3_count'])
    combined = table_calculate(
        combined,
        field='slope_ratio_3',
        operation='divide',
        left='class3_count',
        right='n_slope'
    )

    c4 = class_between_count(slope, 30, 90, 'c4', upper_inclusive=True)
    c4 = table_rename_properties(c4, old=['c4_count'], new=['class4_count'])
    combined = table_join(combined, c4, on=[], fields=['class4_count'])
    combined = table_calculate(
        combined,
        field='slope_ratio_4',
        operation='divide',
        left='class4_count',
        right='n_slope'
    )

    final = table_select(
        combined,
        by=[
            'region',
            'n_elevation',
            'elev_mean',
            'elev_p5',
            'elev_p50',
            'elev_p95',
            'n_slope',
            'slope_mean',
            'slope_ratio_1',
            'slope_ratio_2',
            'slope_ratio_3',
            'slope_ratio_4'
        ]
    )
    return final


jiangning = build_region('dsm_nj', 'jiangning')
huangshan = build_region('dsm_hs', 'huangshan')

result = table_concat(jiangning, huangshan)