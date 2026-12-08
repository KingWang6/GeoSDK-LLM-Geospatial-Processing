metro = geo.vector("metro")
aoi = geo.vector("aoi_nj")
img_may = geo.raster("img_may")
img_nov = geo.raster("img_nov")
mask_pair = geo.raster("mask_pair")
dsm = geo.raster("dsm_nj")

metro_utm = metro.reproject("EPSG:32650")
aoi_utm = aoi.reproject("EPSG:32650")

metro_in_aoi = metro_utm.spatial_filter(aoi_utm, "within")

rings = metro_in_aoi.rings([250, 750])
rings_clipped = rings.clip(aoi_utm)

b8_may = img_may.select("B8")
b4_may = img_may.select("B4")
denom_may = b8_may.add(b4_may)
valid_may = denom_may.abs().compare("gt", 1e-6)
ndvi_may = img_may.normalized_difference("B8", "B4", "ndvi")
ndvi_may = ndvi_may.mask(valid_may)

b8_nov = img_nov.select("B8")
b4_nov = img_nov.select("B4")
denom_nov = b8_nov.add(b4_nov)
valid_nov = denom_nov.abs().compare("gt", 1e-6)
ndvi_nov = img_nov.normalized_difference("B8", "B4", "ndvi")
ndvi_nov = ndvi_nov.mask(valid_nov)

delta_ndvi = ndvi_nov.subtract(ndvi_may)

mask_cond = mask_pair.select("both_dates_valid_1").compare("eq", 1)
delta_masked = delta_ndvi.mask(mask_cond)

ndvi_stats = geo.zonal_statistics_centers(delta_masked, rings_clipped, "ndvi", ["mean", "count"], prefix="ndvi")
dsm_stats = geo.zonal_statistics_centers(dsm, rings_clipped, "Elevation", ["mean", "count"], prefix="dsm")

result = ndvi_stats.join(dsm_stats, ["source_id", "ring_id"], ["dsm_mean", "dsm_count"])
result = result.rename_properties(["ndvi_count", "ndvi_mean", "dsm_count", "dsm_mean"], ["n_ndvi10", "delta_ndvi_mean", "n_dsm30", "elevation_mean"])
result = result.select_properties("source_id", "ring_id", "n_ndvi10", "delta_ndvi_mean", "n_dsm30", "elevation_mean")