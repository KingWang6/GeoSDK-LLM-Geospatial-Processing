img = read_raster('img_may')
valid_mask = read_raster('mask_may')

b3 = select_bands(img, names=['B3'])
b8 = select_bands(img, names=['B8'])

den = add_rasters(b3, b8)
den_ok = compare_raster(absolute_raster(den), scalar=1e-6, predicate='gt')

ndwi_raw = divide_rasters(subtract_rasters(b3, b8), den)
ndwi = mask_raster(ndwi_raw, den_ok)
ndwi = mask_raster(ndwi, valid_mask)

water_candidate = compare_raster(ndwi, scalar=0.1, predicate='gt')
water_candidate = rename_bands(water_candidate, names=['water_candidate'])

patches = raster_components(
    water_candidate,
    ndwi,
    band='water_candidate',
    min_cells=5
)

patches = rename_vector_fields(
    patches,
    old=['mean_value'],
    new=['mean_ndwi']
)

patches = select_fields(
    patches,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_ndwi']
)

result = patches