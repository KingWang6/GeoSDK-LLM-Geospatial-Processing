# Load the DSM raster
dsm = read_raster('dsm_hs')

# Compute slope (3x3 Horn) in degrees
slope = derive_terrain(dsm, metric='slope', band='Elevation', z_factor=1.0)

# Identify target pixels: valid and slope >= 25 degrees
target_mask = compare_raster(slope, scalar=25, predicate='ge')

# Rename the binary mask band to a known name for component extraction
target_mask = rename_bands(target_mask, names=['target'])

# Extract four-connected patches with at least 20 cells,
# using the slope raster to compute mean slope per patch
patches = raster_components(
    target_mask,
    values=slope,
    band='target',
    min_cells=20
)

# Rename the mean value field to the required name
patches = rename_vector_fields(
    patches,
    old=['mean_value'],
    new=['mean_slope_deg']
)

# Keep only the required output fields
patches = select_fields(
    patches,
    names=['patch_id', 'pixel_count', 'area_m2', 'mean_slope_deg']
)

# Deliver the result
result = outputs(names=['patches'], values=[patches])