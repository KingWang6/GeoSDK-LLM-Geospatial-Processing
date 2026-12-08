import os
import numpy as np
import rasterio
from rasterio.features import shapes
import geopandas as gpd
from shapely.geometry import shape
from shapely.ops import unary_union

INPUT_PATH = "inputs/resource_000.tif"
OUTPUT_PATH = "outputs/result.gpkg"


class UnionFind:
    def __init__(self, n):
        self.parent = np.arange(n, dtype=np.int64)
        self.rank = np.zeros(n, dtype=np.int64)

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra
            self.rank[ra] += 1


def horn_slope(elev, cellsize):
    h, w = elev.shape
    slope = np.full((h, w), np.nan, dtype=np.float64)

    pad = np.pad(elev, ((1, 1), (1, 1)), mode="constant", constant_values=np.nan)

    z1 = pad[0:h, 0:w]
    z2 = pad[0:h, 1 : w + 1]
    z3 = pad[0:h, 2 : w + 2]
    z4 = pad[1 : h + 1, 0:w]
    z5 = pad[1 : h + 1, 1 : w + 1]
    z6 = pad[1 : h + 1, 2 : w + 2]
    z7 = pad[2 : h + 2, 0:w]
    z8 = pad[2 : h + 2, 1 : w + 1]
    z9 = pad[2 : h + 2, 2 : w + 2]

    valid = (
        np.isfinite(z1)
        & np.isfinite(z2)
        & np.isfinite(z3)
        & np.isfinite(z4)
        & np.isfinite(z5)
        & np.isfinite(z6)
        & np.isfinite(z7)
        & np.isfinite(z8)
        & np.isfinite(z9)
    )

    denom = 8.0 * cellsize
    gx = (z3 + 2.0 * z6 + z9 - z1 - 2.0 * z4 - z7) / denom
    gy = (z1 + 2.0 * z2 + z3 - z7 - 2.0 * z8 - z9) / denom

    with np.errstate(invalid="ignore"):
        s = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))

    slope[valid] = s[valid]
    return slope


def label_components(mask, min_cells):
    h, w = mask.shape
    uf = UnionFind(h * w)
    idx = np.arange(h * w).reshape(h, w)

    # right neighbours
    right = mask[:, :-1] & mask[:, 1:]
    a = idx[:, :-1][right]
    b = idx[:, 1:][right]
    for i in range(a.size):
        uf.union(a[i], b[i])

    # down neighbours
    down = mask[:-1, :] & mask[1:, :]
    a = idx[:-1, :][down]
    b = idx[1:, :][down]
    for i in range(a.size):
        uf.union(a[i], b[i])

    rows, cols = np.where(mask)
    flat = idx[mask]
    roots = np.array([uf.find(x) for x in flat], dtype=np.int64)

    unique, inv = np.unique(roots, return_inverse=True)
    sizes = np.bincount(inv)
    keep_roots = unique[sizes >= min_cells]

    # top-left pixel for each kept component
    top_row = {}
    top_col = {}
    for root, r, c in zip(roots, rows, cols):
        if root not in keep_roots:
            continue
        if root not in top_row or r < top_row[root] or (r == top_row[root] and c < top_col[root]):
            top_row[root] = r
            top_col[root] = c

    sorted_roots = sorted(keep_roots, key=lambda r: (top_row[r], top_col[r]))
    root_to_id = {root: i + 1 for i, root in enumerate(sorted_roots)}

    labels = np.zeros((h, w), dtype=np.int32)
    counts = {}
    for root, cid in root_to_id.items():
        sel = roots == root
        rr = rows[sel]
        cc = cols[sel]
        labels[rr, cc] = cid
        counts[cid] = rr.size

    return labels, counts


def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with rasterio.open(INPUT_PATH) as src:
        elev = src.read(1).astype(np.float64)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

        if nodata is not None:
            if np.isnan(nodata):
                invalid = ~np.isfinite(elev)
            else:
                invalid = ~np.isfinite(elev) | (elev == nodata)
        else:
            invalid = ~np.isfinite(elev)

        elev[invalid] = np.nan

        cellsize_x = abs(transform.a)
        cellsize_y = abs(transform.e)
        pixel_area = cellsize_x * cellsize_y

    slope = horn_slope(elev, cellsize_x)

    with np.errstate(invalid="ignore"):
        target = np.isfinite(slope) & (slope >= 25.0)

    labels, counts = label_components(target, min_cells=20)

    records = []
    max_id = max(counts.keys()) if counts else 0

    if max_id > 0:
        flat_labels = labels.ravel()
        flat_slope = slope.ravel()
        valid = flat_labels > 0
        sum_slope = np.bincount(
            flat_labels[valid], weights=flat_slope[valid], minlength=max_id + 1
        )
        cnt_slope = np.bincount(flat_labels[valid], minlength=max_id + 1)
        mean_slope = sum_slope / cnt_slope

        # polygonize each component, preserving holes
        polys = {}
        for geom, val in shapes(
            labels, mask=labels > 0, transform=transform, connectivity=4
        ):
            cid = int(val)
            polys.setdefault(cid, []).append(shape(geom))

        for cid in sorted(counts.keys()):
            pixel_count = counts[cid]
            parts = polys.get(cid, [])
            if len(parts) == 1:
                geom = parts[0]
            else:
                geom = unary_union(parts)
            records.append(
                {
                    "patch_id": int(cid),
                    "pixel_count": int(pixel_count),
                    "area_m2": float(pixel_count * pixel_area),
                    "mean_slope_deg": float(mean_slope[cid]),
                    "geometry": geom,
                }
            )

    if records:
        gdf = gpd.GeoDataFrame(
            records,
            columns=[
                "patch_id",
                "pixel_count",
                "area_m2",
                "mean_slope_deg",
                "geometry",
            ],
            crs=crs,
        )
        gdf.to_file(OUTPUT_PATH, driver="GPKG", layer="patches", index=False)
    else:
        schema = {
            "geometry": "Polygon",
            "properties": {
                "patch_id": "int",
                "pixel_count": "int",
                "area_m2": "float",
                "mean_slope_deg": "float",
            },
        }
        empty = gpd.GeoDataFrame(
            columns=[
                "patch_id",
                "pixel_count",
                "area_m2",
                "mean_slope_deg",
                "geometry",
            ],
            crs=crs,
        )
        empty.to_file(
            OUTPUT_PATH, driver="GPKG", layer="patches", schema=schema, index=False
        )


if __name__ == "__main__":
    main()