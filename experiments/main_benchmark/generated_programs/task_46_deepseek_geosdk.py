lu = geo.vector("landuse")
dem = geo.raster("landuse_dem")

lu_renamed = lu.rename_properties(["source_id"], ["source_id_src"])
lu_id = lu_renamed.row_id(field="source_id", start=1)

zonal = geo.zonal_statistics_centers(dem, lu_id, "Elevation", ["count", "mean"], prefix="cell")
zonal_renamed = zonal.rename_properties(["cell_mean"], ["mean_elevation"])

result = zonal_renamed.select_properties("source_id", "landuse", "cell_count", "mean_elevation")