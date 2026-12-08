import numpy as np
import rasterio
import geopandas as gpd

# Load raster
with rasterio.open("inputs/resource_001.tif") as src:
    elevation = src.read(1)
    transform = src.transform
    nodata = src.nodata

# Load vector (already has source_id and landuse fields)
gdf = gpd.read_file("inputs/resource_000.gpkg")

height, width = elevation.shape

# Compute pixel center coordinates
x_centers = transform.c + (np.arange(width) + 0.5) * transform.a
y_centers = transform.f + (np.arange(height) + 0.5) * transform.e
xx, yy = np.meshgrid(x_centers, y_centers)

# Vectorized covers (includes boundary) - handle shapely 1.x and 2.x
try:
    from shapely.vectorized import covers as vcovers
    def point_covers(geom, x, y):
        return vcovers(geom, x, y)
except ImportError:
    from shapely import covers as scovers, points as spoints
    def point_covers(geom, x, y):
        pts = spoints(x, y)
        return scovers(geom, pts)

cell_counts = []
mean_elevs = []

for idx, row in gdf.iterrows():
    geom = row.geometry

    if geom is None or geom.is_empty:
        cell_counts.append(0)
        mean_elevs.append(None)
        continue

    minx, miny, maxx, maxy = geom.bounds

    # Convert bbox to pixel index range with margin for safety
    col_min = max(0, int(np.floor((minx - transform.c) / transform.a)) - 2)
    col_max = min(width - 1, int(np.ceil((maxx - transform.c) / transform.a)) + 2)
    row_min = max(0, int(np.floor((maxy - transform.f) / transform.e)) - 2)
    row_max = min(height - 1, int(np.ceil((miny - transform.f) / transform.e)) + 2)

    if col_min > col_max or row_min > row_max:
        cell_counts.append(0)
        mean_elevs.append(None)
        continue

    sub_xx = xx[row_min:row_max + 1, col_min:col_max + 1].ravel()
    sub_yy = yy[row_min:row_max + 1, col_min:col_max + 1].ravel()
    sub_elev = elevation[row_min:row_max + 1, col_min:col_max + 1].ravel().astype(float)

    # covers includes boundary (pixel center on polygon edge counts)
    mask = point_covers(geom, sub_xx, sub_yy)

    # Filter valid elevation values (not nodata, not NaN)
    valid = mask.copy()
    if nodata is not None:
        valid = valid & (sub_elev != nodata)
    valid = valid & ~np.isnan(sub_elev)

    count = int(np.sum(valid))
    if count > 0:
        mean_val = float(np.mean(sub_elev[valid]))
    else:
        mean_val = None

    cell_counts.append(count)
    mean_elevs.append(mean_val)

gdf["cell_count"] = cell_counts
gdf["mean_elevation"] = mean_elevs

# Output only the required fields plus geometry
output = gdf[["source_id", "landuse", "cell_count", "mean_elevation", "geometry"]].copy()
output.to_file("outputs/result.gpkg", driver="GPKG", layer="result", crs="EPSG:32649")