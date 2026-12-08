bus = geo.vector("bus_routes")
aoi = geo.vector("aoi_nj")
may = geo.raster("img_may")
nov = geo.raster("img_nov")
mask = geo.raster("mask_pair")

bus = bus.reproject("EPSG:32650")
aoi = aoi.reproject("EPSG:32650")

points = bus.sample_lines(aoi, 80)

ndvi_may = may.normalized_difference("B8", "B4", "ndvi")
b8_may = may.select("B8")
b4_may = may.select("B4")
denom_may = b8_may.add(b4_may)
abs_denom_may = denom_may.abs()
valid_may = abs_denom_may.compare("gt", 1e-6)
ndvi_may = ndvi_may.mask(valid_may)

ndvi_nov = nov.normalized_difference("B8", "B4", "ndvi")
b8_nov = nov.select("B8")
b4_nov = nov.select("B4")
denom_nov = b8_nov.add(b4_nov)
abs_denom_nov = denom_nov.abs()
valid_nov = abs_denom_nov.compare("gt", 1e-6)
ndvi_nov = ndvi_nov.mask(valid_nov)

mask_band = mask.select("both_dates_valid_1")
ndvi_may = ndvi_may.mask(mask_band)
ndvi_nov = ndvi_nov.mask(mask_band)

points = points.row_id("row_id")
pts_may = ndvi_may.sample(points, "ndvi", "ndvi_may")
pts_nov = ndvi_nov.sample(points, "ndvi", "ndvi_nov")

result = pts_may.join(pts_nov, on=["row_id"], fields=["ndvi_nov"])
result = result.calculate("delta_ndvi", "subtract", "ndvi_nov", "ndvi_may")
result = result.select_properties("source_id", "part_id", "chainage_m", "ndvi_may", "ndvi_nov", "delta_ndvi")