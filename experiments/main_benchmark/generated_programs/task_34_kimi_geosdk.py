may = geo.raster('img_may')
nov = geo.raster('img_nov')
mask_raster = geo.raster('mask_pair')

may_b3 = may.select('B3')
may_b8 = may.select('B8')
nov_b3 = nov.select('B3')
nov_b8 = nov.select('B8')

may_num = may_b3.subtract(may_b8)
may_den = may_b3.add(may_b8)
nov_num = nov_b3.subtract(nov_b8)
nov_den = nov_b3.add(nov_b8)

ndwi_may_raw = may_num.divide(may_den)
ndwi_nov_raw = nov_num.divide(nov_den)

valid_mask = mask_raster.select('both_dates_valid_1').compare('eq', 1)

may_den_valid = may_den.abs().compare('gt', 1e-6)
nov_den_valid = nov_den.abs().compare('gt', 1e-6)

ndwi_may = ndwi_may_raw.mask(may_den_valid).mask(valid_mask)
ndwi_nov = ndwi_nov_raw.mask(nov_den_valid).mask(valid_mask)

water_may = ndwi_may.compare('gt', 0.1)
water_nov = ndwi_nov.compare('gt', 0.1)

not_may = water_may.compare('eq', 0)
not_nov = water_nov.compare('eq', 0)

gain_mask = water_nov.multiply(not_may).rename('class')
loss_mask = water_may.multiply(not_nov).rename('class')
persistent_mask = water_may.multiply(water_nov).rename('class')

gain_parts = gain_mask.components(band='class', min_cells=1)
loss_parts = loss_mask.components(band='class', min_cells=1)
persistent_parts = persistent_mask.components(band='class', min_cells=1)

gain_dissolved = gain_parts.dissolve()
loss_dissolved = loss_parts.dissolve()
persistent_dissolved = persistent_parts.dissolve()

gain_zonal = geo.zonal_statistics_centers(gain_mask, gain_dissolved, band='class', statistics=['count'])
loss_zonal = geo.zonal_statistics_centers(loss_mask, loss_dissolved, band='class', statistics=['count'])
persistent_zonal = geo.zonal_statistics_centers(persistent_mask, persistent_dissolved, band='class', statistics=['count'])

gain_zonal = gain_zonal.rename_properties(['stat_count'], ['pixel_count'])
loss_zonal = loss_zonal.rename_properties(['stat_count'], ['pixel_count'])
persistent_zonal = persistent_zonal.rename_properties(['stat_count'], ['pixel_count'])

gain_zonal = gain_zonal.measure('area_m2', 'area')
loss_zonal = loss_zonal.measure('area_m2', 'area')
persistent_zonal = persistent_zonal.measure('area_m2', 'area')

gain_zonal = gain_zonal.set_property('category', 'gain')
loss_zonal = loss_zonal.set_property('category', 'loss')
persistent_zonal = persistent_zonal.set_property('category', 'persistent')

combined = gain_zonal.concat(loss_zonal).concat(persistent_zonal)

result = combined.select_properties('category', 'pixel_count', 'area_m2')