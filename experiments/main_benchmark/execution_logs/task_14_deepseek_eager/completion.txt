img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

def compute_ndvi(image):
    b4 = select_bands(image, names=['B4'])
    b8 = select_bands(image, names=['B8'])
    numerator = subtract_rasters(b8, b4)
    denominator = add_rasters(b8, b4)
    abs_denominator = absolute_raster(denominator)
    valid_denominator = compare_raster(
        abs_denominator,
        scalar=1e-6,
        predicate='gt'
    )
    ndvi = divide_rasters(numerator, denominator)
    ndvi = mask_raster(ndvi, valid_denominator)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi

ndvi_may = compute_ndvi(img_may)
ndvi_nov = compute_ndvi(img_nov)

delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

both_dates_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
delta_common = mask_raster(delta_ndvi, both_dates_valid)
delta_common = rename_bands(delta_common, names=['delta_ndvi'])

target = compare_raster(delta_common, scalar=-0.15, predicate='le')
target = rename_bands(target, names=['target'])

patches = raster_components(
    target,
    values=delta_common,
    band='target',
    min_cells=20
)

if 'mean_value' in patches.columns:
    patches = rename_vector_fields(
        patches,
        old=['mean_value'],
        new=['mean_delta_ndvi']
    )

patches = select_fields(
    patches,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_delta_ndvi']
)

patches = reproject_vector(patches, crs='EPSG:32650')

result = patches