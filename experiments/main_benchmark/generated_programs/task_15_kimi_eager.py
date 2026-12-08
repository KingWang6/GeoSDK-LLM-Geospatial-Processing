# Load inputs
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask = read_raster('mask_pair')

# Helper to compute NDWI with explicit denominator threshold
def compute_ndwi(img):
    b3 = select_bands(img, names=['B3'])
    b8 = select_bands(img, names=['B8'])
    denominator = add_rasters(b3, b8)
    numerator = subtract_rasters(b3, b8)
    ndwi_raw = divide_rasters(numerator, denominator)
    abs_den = absolute_raster(denominator)
    valid_den = compare_raster(abs_den, scalar=1e-6, predicate='gt')
    ndwi = mask_raster(ndwi_raw, valid_den)
    return ndwi

ndwi_may_raw = compute_ndwi(img_may)
ndwi_nov_raw = compute_ndwi(img_nov)

ndwi_may = rename_bands(ndwi_may_raw, names=['ndwi_may'])
ndwi_nov = rename_bands(ndwi_nov_raw, names=['ndwi_nov'])

# Delta NDWI (November - May)
delta_ndwi_raw = subtract_rasters(ndwi_nov, ndwi_may)
delta_ndwi = rename_bands(delta_ndwi_raw, names=['delta_ndwi'])

# Target conditions: May NDWI <= 0.1, November NDWI > 0.1, mask_pair == 1
may_le = compare_raster(ndwi_may, scalar=0.1, predicate='le')
nov_gt = compare_raster(ndwi_nov, scalar=0.1, predicate='gt')
mask_valid = compare_raster(mask, scalar=1, predicate='eq')

target = multiply_rasters(may_le, nov_gt)
target = multiply_rasters(target, mask_valid)
target = rename_bands(target, names=['target'])

# Four-connected components, minimum 8 cells, with mean delta NDWI
components = raster_components(target, values=delta_ndwi, band='target', min_cells=8)

# Rename mean value and keep only required fields
components = rename_vector_fields(components, old=['mean_value'], new=['mean_delta_ndwi'])
result = select_fields(components, names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndwi'])