def compute_window_metrics(resource_id):
    dsm = read_raster(resource_id)

    window_max = raster_focal(dsm, statistic='max', size=11)
    window_min = raster_focal(dsm, statistic='min', size=11)
    window_mean = raster_focal(dsm, statistic='mean', size=11)

    relief = subtract_rasters(window_max, window_min)
    relief = rename_bands(relief, names=['relief_11'])

    local_deviation = subtract_rasters(dsm, window_mean)
    local_deviation = rename_bands(local_deviation, names=['local_deviation_11'])

    return raster_stack(relief, local_deviation)


jiangning = compute_window_metrics('dsm_nj')
huangshan = compute_window_metrics('dsm_hs')

result = outputs(
    names=['jiangning', 'huangshan'],
    values=[jiangning, huangshan]
)