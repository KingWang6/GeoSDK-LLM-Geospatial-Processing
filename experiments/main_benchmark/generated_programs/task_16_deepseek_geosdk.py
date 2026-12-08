dsm = geo.raster("dsm_hs")
slope = dsm.terrain("slope", band="Elevation", z_factor=1.0)
target = slope.compare("ge", 25.0)
target = target.rename("target")
patches = target.components("target", min_cells=20, values=slope)
patches = patches.rename_properties(["mean_value"], ["mean_slope_deg"])
patches = patches.select_properties("pixel_count", "area_m2", "mean_slope_deg")
patches = patches.row_id("patch_id", start=1)
result = patches