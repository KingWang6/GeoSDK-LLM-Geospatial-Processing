# Load inputs
bus_routes = read_vector('bus_routes')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')

# Work in EPSG:32650 for metric distances and raster alignment
routes_32650 = reproject_vector(bus_routes, crs='EPSG:32650')
aoi_32650 = reproject_vector(aoi_nj, crs='EPSG:32650')

# Sample bus routes inside AOI every 80 m
sample_points = vector_sample_lines(
    routes_32650,
    aoi_32650,
    distance=80,
    id_field='source_id'
)

# Helper to compute NDVI with denominator guard (|B8+B4| > 1e-6)
def compute_ndvi(image):
    b8 = select_bands(image, names=['B8'])
    b4 = select_bands(image, names=['B4'])
    s = add_rasters(b8, b4)
    d = subtract_rasters(b8, b4)
    abs_s = absolute_raster(s)
    valid = compare_raster(abs_s, scalar=1e-6, predicate='gt')
    ndvi = divide_rasters(d, s)
    ndvi = mask_raster(ndvi, valid)
    ndvi = rename_bands(ndvi, names=['NDVI'])
    return ndvi

ndvi_may = compute_ndvi(img_may)
ndvi_nov = compute_ndvi(img_nov)

# Delta only where both NDVI are valid and mask_pair == 1
delta_raw = subtract_rasters(ndvi_nov, ndvi_may)
mask_valid = compare_raster(mask_pair, scalar=1, predicate='eq')
delta = mask_raster(delta_raw, mask_valid)
delta = rename_bands(delta, names=['delta'])

# Sample indices at the route sample points
sample_points = raster_sample(ndvi_may, sample_points, band='NDVI', field='ndvi_may')
sample_points = raster_sample(ndvi_nov, sample_points, band='NDVI', field='ndvi_nov')
sample_points = raster_sample(delta, sample_points, band='delta', field='delta_ndvi')

# Keep only the required output fields
result = select_fields(
    sample_points,
    names=['source_id', 'part_id', 'chainage_m', 'ndvi_may', 'ndvi_nov', 'delta_ndvi']
)