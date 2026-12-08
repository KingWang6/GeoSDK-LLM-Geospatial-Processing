def compute_local_metrics(dsm_id):
    dsm = read_raster(dsm_id)

    focal_min = raster_focal(dsm, statistic='min', size=11)
    focal_max = raster_focal(dsm, statistic='max', size=11)
    focal_mean = raster_focal(dsm, statistic='mean', size=11)

    relief = subtract_rasters(focal_max, focal_min)
    relief = rename_bands(relief, names=['relief_11'])

    local_deviation = subtract_rasters(dsm, focal_mean)
    local_deviation = rename_bands(local_deviation, names=['local_deviation_11'])

    return raster_stack(relief, local_deviation)


jiangning = compute_local_metrics('dsm_nj')
huangshan = compute_local_metrics('dsm_hs')

result = outputs(
    names=['jiangning', 'huangshan'],
    values=[jiangning, huangshan]
)