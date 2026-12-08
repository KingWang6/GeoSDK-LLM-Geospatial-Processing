image = read_raster('dsm_hs')

# Calculate slope using Horn's 3x3 formula (derive_terrain uses affine units, 30m pixels → denominator 240)
slope = derive_terrain(image, metric='slope', band='Elevation', z_factor=1.0)

# Binary mask: 1 where slope >= 25°, 0 otherwise (invalid slope cells remain masked)
target = compare_raster(slope, scalar=25, predicate='ge')

# Connected components (4-connected), min 20 cells, mean slope from values band
components = raster_components(target, values=slope, band='slope', min_cells=20)

# Rename mean_value → mean_slope_deg to match required output schema
result = rename_vector_fields(components, old=['mean_value'], new=['mean_slope_deg'])