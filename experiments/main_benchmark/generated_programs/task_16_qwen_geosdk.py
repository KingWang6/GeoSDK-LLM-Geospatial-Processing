dsm = geo.raster("dsm_hs")
slope = dsm.terrain(metric="slope", band="Elevation", z_factor=1.0)
mask = slope.compare("ge", scalar=25)
patches = mask.components(band="slope", min_cells=20, values=slope)
patches = patches.rename_properties(["mean_value"], ["mean_slope_deg"])
result = patches