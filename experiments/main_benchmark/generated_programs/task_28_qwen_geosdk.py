aoi = geo.vector("aoi_nj")
img = geo.raster("img_may")
dsm_r = geo.raster("dsm_nj")

aoi_utm = aoi.reproject("EPSG:32650")
grid = aoi_utm.grid(2, 2, field="grid_id")

b3 = img.select("B3")
b8 = img.select("B8")
denom = b3.add(b8)
numer = b3.subtract(b8)
ndwi = numer.divide(denom)
denom_abs = denom.abs()
valid = denom_abs.compare("gt", 1e-6)
ndwi = ndwi.mask(valid)
ndwi = ndwi.rename("ndwi")

dsm = dsm_r.select("Elevation")

ndwi_stats = geo.zonal_statistics_centers(ndwi, grid, band="ndwi", statistics=["count", "mean"], prefix="ndwi")
dsm_stats = geo.zonal_statistics_centers(dsm, grid, band="Elevation", statistics=["count", "mean"], prefix="dsm")

combined = ndwi_stats.join(dsm_stats, on=["grid_id"], fields=["dsm_count", "dsm_mean"])
combined = combined.rename_properties(["ndwi_count", "dsm_count", "dsm_mean"], ["n_ndwi10", "n_dsm30", "elevation_mean"])
result = combined.select_properties("grid_id", "n_ndwi10", "ndwi_mean", "n_dsm30", "elevation_mean")