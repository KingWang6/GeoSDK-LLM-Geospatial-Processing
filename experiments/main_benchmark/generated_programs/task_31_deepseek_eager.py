metro = read_vector('metro')
aoi_nj = read_vector('aoi_nj')
img_may = read_raster('img_may')
img_nov = read_raster('img_nov')
mask_pair = read_raster('mask_pair')
dsm_nj = read_raster('dsm_nj')

# Use projected coordinates for all distance, buffer, area, and pixel-center work.
metro_utm = reproject_vector(metro, crs='EPSG:32650')
aoi_utm = reproject_vector(aoi_nj, crs='EPSG:32650')

# Only stations whose centers fall inside the AOI.
stations = filter_features(metro_utm, aoi_utm, predicate='within')

# Two mutually exclusive rings per station, clipped to the AOI.
rings = create_buffer_rings(stations, radii=[250, 750])
rings = clip_vector(rings, aoi_utm)

# NDVI for May, invalid where input masks or denominator threshold fails.
may_b8 = select_bands(img_may, names=['B8'])
may_b4 = select_bands(img_may, names=['B4'])
denom_may = add_rasters(may_b8, other=may_b4)
cond_may = compare_raster(absolute_raster(denom_may), scalar=1e-6, predicate='gt')
ndvi_may_raw = normalized_difference(img_may, 'B8', 'B4', name='NDVI_may')
ndvi_may = mask_raster(ndvi_may_raw, cond_may)

# NDVI for November, invalid where input masks or denominator threshold fails.
nov_b8 = select_bands(img_nov, names=['B8'])
nov_b4 = select_bands(img_nov, names=['B4'])
denom_nov = add_rasters(nov_b8, other=nov_b4)
cond_nov = compare_raster(absolute_raster(denom_nov), scalar=1e-6, predicate='gt')
ndvi_nov_raw = normalized_difference(img_nov, 'B8', 'B4', name='NDVI_nov')
ndvi_nov = mask_raster(ndvi_nov_raw, cond_nov)

# November minus May, restricted to paired valid support and mask_pair == 1.
delta_ndvi = subtract_rasters(ndvi_nov, other=ndvi_may)
mask_cond = compare_raster(mask_pair, scalar=1, predicate='eq')
delta_ndvi = mask_raster(delta_ndvi, mask_cond)
delta_ndvi = rename_bands(delta_ndvi, names=['delta_ndvi'])

# NDVI difference statistics on the 10 m grid.
ndvi_stats = zonal_statistics_centers(
    delta_ndvi,
    rings,
    band='delta_ndvi',
    statistics=['count', 'mean'],
    prefix='ndvi',
    exclusive_by='source_id',
)
ndvi_stats = rename_vector_fields(
    ndvi_stats,
    old=['ndvi_count', 'ndvi_mean'],
    new=['n_ndvi10', 'delta_ndvi_mean'],
)

# DSM elevation statistics on the original 30 m support.
dsm_stats = zonal_statistics_centers(
    dsm_nj,
    rings,
    band='Elevation',
    statistics=['count', 'mean'],
    prefix='dsm',
    exclusive_by='source_id',
)
dsm_stats = rename_vector_fields(
    dsm_stats,
    old=['dsm_count', 'dsm_mean'],
    new=['n_dsm30', 'elevation_mean'],
)

# Combine the two sets of ring statistics by key.
joined = vector_join(
    ndvi_stats,
    dsm_stats,
    on=['source_id', 'ring_id'],
    fields=['n_dsm30', 'elevation_mean'],
)

# Keep only the required output fields and geometry.
result = select_fields(
    joined,
    names=[
        'source_id',
        'ring_id',
        'n_ndvi10',
        'delta_ndvi_mean',
        'n_dsm30',
        'elevation_mean',
    ],
)