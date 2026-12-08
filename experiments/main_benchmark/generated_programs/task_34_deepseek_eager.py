img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

ndwi_may = normalized_difference(img_may, 'B3', 'B8', name='NDWI_may')
ndwi_nov = normalized_difference(img_nov, 'B3', 'B8', name='NDWI_nov')

def valid_index_mask(index_raster):
    le_zero = compare_raster(index_raster, scalar=0, predicate='le')
    gt_zero = compare_raster(index_raster, scalar=0, predicate='gt')
    return add_rasters(le_zero, gt_zero)

valid_may = valid_index_mask(ndwi_may)
valid_nov = valid_index_mask(ndwi_nov)

mask_pair_valid = compare_raster(mask_pair, scalar=0, predicate='gt')

common_valid = multiply_rasters(
    multiply_rasters(valid_may, valid_nov),
    mask_pair_valid
)

may_water_raw = compare_raster(ndwi_may, scalar=0.1, predicate='gt')
nov_water_raw = compare_raster(ndwi_nov, scalar=0.1, predicate='gt')

may_water = mask_raster(may_water_raw, common_valid)
nov_water = mask_raster(nov_water_raw, common_valid)

may_zero = compare_raster(may_water, scalar=0, predicate='eq')
nov_zero = compare_raster(nov_water, scalar=0, predicate='eq')

gain_01 = multiply_rasters(nov_water, may_zero)
loss_01 = multiply_rasters(may_water, nov_zero)
persistent_01 = multiply_rasters(may_water, nov_water)

gain_code = gain_01
loss_code = multiply_rasters(loss_01, scalar=2)
persistent_code = multiply_rasters(persistent_01, scalar=3)

class_values = add_rasters(
    add_rasters(gain_code, loss_code),
    persistent_code
)

is_target_class = compare_raster(class_values, scalar=0, predicate='gt')
class_raster = mask_raster(class_values, is_target_class)
class_raster = rename_bands(class_raster, names=['class'])

polygons = polygonize_raster(
    class_raster,
    band='class',
    code_field='class_code',
    area_field='area_m2'
)

def class_record(code, category):
    subset = vector_filter(polygons, field='class_code', predicate='eq', value=code)
    subset = vector_set_property(subset, field='category', value=category)
    subset = select_fields(subset, names=['category', 'pixel_count', 'area_m2'])
    return subset

gain_vector = class_record(1, 'gain')
loss_vector = class_record(2, 'loss')
persistent_vector = class_record(3, 'persistent')

combined = vector_concat(gain_vector, loss_vector)
combined = vector_concat(combined, persistent_vector)

completed = vector_complete(
    combined,
    field='category',
    values=['gain', 'loss', 'persistent'],
    zero_fields=['pixel_count', 'area_m2']
)

result = select_fields(completed, names=['category', 'pixel_count', 'area_m2'])