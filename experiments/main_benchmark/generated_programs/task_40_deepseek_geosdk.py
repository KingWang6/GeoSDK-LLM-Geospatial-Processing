may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask_pair = geo.raster('mask_pair')
dsm = geo.raster('dsm_nj')

may_ndvi = may.normalized_difference('B8', 'B4', name='ndvi_may')
nov_ndvi = nov.normalized_difference('B8', 'B4', name='ndvi_nov')

may_denom = may.select('B8').add(may.select('B4'))
nov_denom = nov.select('B8').add(nov.select('B4'))
may_denom_ok = may_denom.abs().compare('gt', 1e-6).rename('cond')
nov_denom_ok = nov_denom.abs().compare('gt', 1e-6).rename('cond')
mask_ok = mask_pair.compare('eq', 1).rename('cond')
common_ok = may_denom_ok.multiply(nov_denom_ok).multiply(mask_ok).rename('common_ok')

may_ndvi_common = may_ndvi.mask(common_ok).rename('ndvi_may')
nov_ndvi_common = nov_ndvi.mask(common_ok).rename('ndvi_nov')

may30 = may_ndvi_common.aggregate(3, 5).rename('ndvi_may30')
nov30 = nov_ndvi_common.aggregate(3, 5).rename('ndvi_nov30')
delta30 = nov30.subtract(may30).rename('delta_ndvi30')

dsm_reclass = dsm.reclassify(breaks=[50, 100, 150], values=[1, 2, 3, 4])
bands_raw = dsm_reclass.polygonize(band='Elevation', code_field='elev_band', area_field='area')
bands_renamed = bands_raw.rename_properties(['pixel_count'], ['n_dsm'])
bands = bands_renamed.select_properties('elev_band', 'n_dsm')
bands_complete = bands.complete(field='elev_band', values=[1, 2, 3, 4], zero_fields=['n_dsm'])

bands_may = geo.zonal_statistics(may30, bands_complete, band='ndvi_may30', statistics=['count', 'mean'], prefix='may')
bands_nov = geo.zonal_statistics(nov30, bands_may, band='ndvi_nov30', statistics=['mean'], prefix='nov')
bands_delta = geo.zonal_statistics(delta30, bands_nov, band='delta_ndvi30', statistics=['mean'], prefix='delta')

bands_final = bands_delta.rename_properties(['may_count', 'may_mean', 'nov_mean', 'delta_mean'], ['n_pair30', 'may_ndvi_mean', 'nov_ndvi_mean', 'delta_ndvi_mean'])
result = bands_final.select_properties('elev_band', 'n_dsm', 'n_pair30', 'may_ndvi_mean', 'nov_ndvi_mean', 'delta_ndvi_mean')
result = result.reproject('EPSG:32650')