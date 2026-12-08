# Read inputs
bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Reproject vectors to EPSG:32650 (matching raster CRS)
bus_routes_utm = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

# Compute NDVI for both images: (B8 - B4) / (B8 + B4)
ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='NDVI')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='NDVI')

# Create mask condition: keep only pixels where mask_pair == 1
mask_condition = compare_raster(mask_pair, scalar=1, predicate='eq')

# Apply mask to both NDVI rasters
ndvi_may_masked = mask_raster(ndvi_may, mask_condition)
ndvi_nov_masked = mask_raster(ndvi_nov, mask_condition)

# Sample bus routes within AOI every 80 meters
samples = vector_sample_lines(bus_routes_utm, aoi_utm, distance=80, id_field='source_id')

# Sample NDVI values at each point from masked rasters
samples_may = raster_sample(ndvi_may_masked, samples, band='NDVI', field='ndvi_may')
samples_nov = raster_sample(ndvi_nov_masked, samples_may, band='NDVI', field='ndvi_nov')

# Compute delta_ndvi = ndvi_nov - ndvi_may (null propagates if either is null)
samples_final = vector_calculate(samples_nov, field='delta_ndvi', operation='subtract', left='ndvi_nov', right='ndvi_may')

# Select only required fields
result = select_fields(samples_final, names=['source_id', 'part_id', 'chainage_m', 'ndvi_may', 'ndvi_nov', 'delta_ndvi'])