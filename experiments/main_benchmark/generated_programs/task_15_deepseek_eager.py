img_may = read_raster("img_may")
img_nov = read_raster("img_nov")
mask_pair = read_raster("mask_pair")

mask_band = select_bands(mask_pair, names=["both_dates_valid_1"])
mask_ok = compare_raster(mask_band, scalar=1, predicate="eq")


def make_ndwi(image):
    b3 = select_bands(image, names=["B3"])
    b8 = select_bands(image, names=["B8"])

    numerator = subtract_rasters(b3, b8)
    denominator = add_rasters(b3, b8)

    denominator_abs = absolute_raster(denominator)
    denominator_ok = compare_raster(denominator_abs, scalar=1e-6, predicate="gt")

    ndwi = divide_rasters(numerator, denominator)
    ndwi = mask_raster(ndwi, denominator_ok)
    return ndwi


may_ndwi = make_ndwi(img_may)
nov_ndwi = make_ndwi(img_nov)

may_ndwi = mask_raster(may_ndwi, mask_ok)
nov_ndwi = mask_raster(nov_ndwi, mask_ok)

may_condition = compare_raster(may_ndwi, scalar=0.1, predicate="le")
nov_condition = compare_raster(nov_ndwi, scalar=0.1, predicate="gt")

target = multiply_rasters(may_condition, nov_condition)
target = reclassify_raster(target, breaks=[0.5], values=[0, 1])
target = rename_bands(target, names=["target"])

delta_ndwi = subtract_rasters(nov_ndwi, may_ndwi)
delta_ndwi = rename_bands(delta_ndwi, names=["delta_ndwi"])

patches = raster_components(
    target,
    values=delta_ndwi,
    band="target",
    min_cells=8
)

patches = rename_vector_fields(
    patches,
    old=["mean_value"],
    new=["mean_delta_ndwi"]
)

result = select_fields(
    patches,
    names=["patch_id", "pixel_count", "area_m2", "mean_delta_ndwi"]
)