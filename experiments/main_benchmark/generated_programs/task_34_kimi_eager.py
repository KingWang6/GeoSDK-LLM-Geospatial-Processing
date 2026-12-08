# 读取输入
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# 共同有效掩膜（mask_pair == 1）
mask_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
mask_valid = rename_bands(mask_valid, names=['valid'])

def compute_ndwi(image):
    """计算 NDWI = (B3 - B8) / (B3 + B8)，并屏蔽分母绝对值 <= 1e-6 的像元。"""
    b3 = rename_bands(select_bands(image, names=['B3']), names=['x'])
    b8 = rename_bands(select_bands(image, names=['B8']), names=['x'])
    s = add_rasters(b3, b8)
    d = subtract_rasters(b3, b8)
    ndwi = divide_rasters(d, s)
    den_ok = compare_raster(absolute_raster(s), scalar=1e-6, predicate='gt')
    ndwi = mask_raster(ndwi, den_ok)
    ndwi = mask_raster(ndwi, mask_valid)
    return ndwi

ndwi_may = compute_ndwi(img_may)
ndwi_nov = compute_ndwi(img_nov)

# 水体候选：NDWI > 0.1
may_water = compare_raster(ndwi_may, scalar=0.1, predicate='gt')
nov_water = compare_raster(ndwi_nov, scalar=0.1, predicate='gt')

# 统一波段名，便于后续代数运算
may_water = rename_bands(may_water, names=['water'])
nov_water = rename_bands(nov_water, names=['water'])

# 三类别
persistent = multiply_rasters(may_water, nov_water)          # 两期都是
gain = subtract_rasters(nov_water, persistent)               # 新增
loss = subtract_rasters(may_water, persistent)               # 消失

def polygonize_category(raster, category_name):
    """将 0/1 类别栅格转为面，并设置 category、保留 pixel_count 与 area_m2。"""
    lbl = reclassify_raster(raster, breaks=[0.5], values=[0, 1])
    lbl = rename_bands(lbl, names=[category_name])
    vec = polygonize_raster(lbl, band=category_name, code_field='code', area_field='area')
    vec = vector_set_property(vec, field='category', value=category_name)
    vec = rename_vector_fields(vec, old=['area'], new=['area_m2'])
    vec = select_fields(vec, names=['category', 'pixel_count', 'area_m2'])
    return vec

gain_vec = polygonize_category(gain, 'gain')
loss_vec = polygonize_category(loss, 'loss')
persistent_vec = polygonize_category(persistent, 'persistent')

# 合并并补全空类别
combined = vector_concat(gain_vec, loss_vec)
combined = vector_concat(combined, persistent_vec)
combined = vector_complete(
    combined,
    field='category',
    values=['gain', 'loss', 'persistent'],
    zero_fields=['pixel_count', 'area_m2']
)

result = combined