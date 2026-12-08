bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

bus_renamed = rename_vector_fields(bus_routes, old=['source_id'], new=['orig_source_id'])
bus_with_id = vector_row_id(bus_renamed, field='source_id', start=0)

bus_proj = reproject_vector(bus_with_id, crs='EPSG:32650')
aoi_proj = reproject_vector(aoi_nj, crs='EPSG:32650')

ndvi_may = normalized_difference(img_may, 'B8', 'B4', name='ndvi_may')
ndvi_nov = normalized_difference(img_nov, 'B8', 'B4', name='ndvi_nov')

b8_may = select_bands(img_may, names=['B8'])
b4_may = select_bands(img_may, names=['B4'])
den_may = add_rasters(b8_may, b4_may)
den_cond_may = compare_raster(absolute_raster(den_may), scalar=1e-6, predicate='gt')

b8_nov = select_bands(img_nov, names=['B8'])
b4_nov = select_bands(img_nov, names=['B4'])
den_nov = add_rasters(b8_nov, b4_nov)
den_cond_nov = compare_raster(absolute_raster(den_nov), scalar=1e-6, predicate='gt')

ndvi_may = mask_raster(ndvi_may, den_cond_may)
ndvi_nov = mask_raster(ndvi_nov, den_cond_nov)

mask_cond = compare_raster(mask_pair, scalar=1, predicate='eq')

delta_ndvi = subtract_rasters(ndvi_nov, ndvi_may)
delta_ndvi = mask_raster(delta_ndvi, mask_cond)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

points = vector_sample_lines(bus_proj, aoi_proj, distance=80, id_field='source_id')
points = raster_sample(ndvi_may, points, band='ndvi_may', field='ndvi_may')
points = raster_sample(ndvi_nov, points, band='ndvi_nov', field='ndvi_nov')
points = raster_sample(delta_ndvi, points, band='delta_ndvi', field='delta_ndvi')

result = select_fields(
    points,
    names=['source_id', 'part_id', 'chainage_m', 'ndvi_may', 'ndvi_nov', 'delta_ndvi']
)