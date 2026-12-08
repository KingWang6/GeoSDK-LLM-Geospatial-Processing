dsm = read_raster('dsm_hs')

slope = derive_terrain(dsm, metric='slope', band='Elevation')

target = compare_raster(slope, scalar=25.0, predicate='ge')
target = rename_bands(target, names=['target'])

patches = raster_components(
    target,
    slope,
    band='target',
    min_cells=20
)

patches = select_fields(patches, names=['pixel_count', 'area_m2', 'mean_value'])
patches = vector_row_id(patches, field='patch_id', start=1)
patches = rename_vector_fields(
    patches,
    old=['mean_value'],
    new=['mean_slope_deg']
)
patches = select_fields(
    patches,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_slope_deg']
)

result = patches