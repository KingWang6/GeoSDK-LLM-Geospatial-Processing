landuse = read_vector("landuse")
dem = read_raster("landuse_dem")

elevation = select_bands(dem, names=["Elevation"])

focal_max = raster_focal(elevation, statistic="max", size=3)
focal_min = raster_focal(elevation, statistic="min", size=3)

relief = subtract_rasters(focal_max, focal_min)
relief = rename_bands(relief, names=["relief"])

zonal = zonal_statistics_centers(
    relief,
    landuse,
    band="relief",
    statistics=["count", "mean"],
    prefix="relief",
    all_touched=False,
)

zonal = rename_vector_fields(
    zonal,
    old=["relief_mean"],
    new=["mean_relief_m"],
)

result = select_fields(
    zonal,
    names=["source_id", "landuse", "relief_count", "mean_relief_m"],
)