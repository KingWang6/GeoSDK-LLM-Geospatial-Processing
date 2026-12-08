"""Download reproducible real-data raster subsets, without changing SDK or tasks."""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import getproxies

import httpx
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "experiment_rasters_v1"
API = "https://earth-search.aws.element84.com/v1/search"
CRS = "EPSG:32650"
SIDE = 10200
GOOD_SCL = [4, 5, 6]  # vegetation, not vegetated, water; strict clear-pixel policy
SITES = {"nanjing_jiangning": (118.80, 31.90), "anhui_huangshan": (118.17, 30.12)}
BANDS = {"green": "B3", "red": "B4", "nir": "B8"}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def grid(lon, lat, resolution):
    x, y = Transformer.from_crs(4326, CRS, always_xy=True).transform(lon, lat)
    left = math.floor((x - SIDE / 2) / 60) * 60
    top = math.ceil((y + SIDE / 2) / 60) * 60
    return from_origin(left, top, resolution, resolution), SIDE // resolution


def bounds_for(transform):
    return (transform.c, transform.f - SIDE, transform.c + SIDE, transform.f)


def https_url(url):
    if url.startswith("s3://"):
        bucket, key = url[5:].split("/", 1)
        return f"https://{bucket}.s3.amazonaws.com/{key}"
    return url


def write_tif(path, array, transform, crs, nodata, descriptions, tags=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if array.ndim == 2:
        array = array[None, ...]
    temporary = path.with_suffix(".partial.tif")
    with rasterio.open(
        temporary,
        "w",
        driver="GTiff",
        height=array.shape[1],
        width=array.shape[2],
        count=array.shape[0],
        dtype=array.dtype,
        crs=crs,
        transform=transform,
        nodata=nodata,
        tiled=True,
        compress="deflate",
        predictor=3 if array.dtype.kind == "f" else 2,
    ) as dst:
        dst.write(array)
        for index, name in enumerate(descriptions, 1):
            dst.set_band_description(index, name)
        if tags:
            dst.update_tags(**{k: str(v) for k, v in tags.items()})
    os.replace(temporary, path)


def search(client, label, query):
    response = client.post(API, json=query)
    response.raise_for_status()
    result = response.json()
    save_json(OUT / "metadata" / f"{label}_search.json", {"request": query, "response": result})
    if not result["features"]:
        raise RuntimeError(f"No source items for {label}")
    return result["features"]


def read_exact_asset(item, asset, transform, size):
    url = https_url(item["assets"][asset]["href"])
    resolution = transform.a
    with rasterio.open(url) as src:
        if src.crs.to_string() != CRS or not np.allclose(src.res, (resolution, resolution)):
            raise RuntimeError(f"Unexpected source grid: {item['id']} {asset}")
        window = from_bounds(*bounds_for(transform), transform=src.transform)
        offsets = [window.col_off, window.row_off, window.width, window.height]
        if not np.allclose(offsets, np.round(offsets), atol=1e-6, rtol=0):
            raise RuntimeError("Source crop is not aligned")
        window = Window(*np.round(offsets).astype(int))
        if (
            window.col_off < 0
            or window.row_off < 0
            or window.col_off + size > src.width
            or window.row_off + size > src.height
        ):
            raise RuntimeError("AOI not completely covered by source")
        data = src.read(1, window=window)
        if data.shape != (size, size):
            raise RuntimeError("Unexpected crop shape")
        return data, src.nodata, url


def sentinel(client):
    transform, size = grid(*SITES["nanjing_jiangning"], 10)
    transform20, size20 = grid(*SITES["nanjing_jiangning"], 20)
    bbox = transform_bounds(CRS, 4326, *bounds_for(transform), densify_pts=21)
    selections, common = [], None
    for season, interval in [
        ("spring", "2024-04-01T00:00:00Z/2024-06-30T23:59:59Z"),
        ("autumn", "2024-09-01T00:00:00Z/2024-11-30T23:59:59Z"),
    ]:
        candidates = search(
            client,
            season,
            {
                "collections": ["sentinel-2-c1-l2a"],
                "bbox": list(bbox),
                "datetime": interval,
                "query": {"eo:cloud_cover": {"lt": 15}},
                "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}],
                "limit": 5,
            },
        )
        diagnostics = []
        chosen = None
        for item in candidates:
            print(f"Checking local clear pixels: {item['id']}", flush=True)
            scl, _, scl_url = read_exact_asset(item, "scl", transform20, size20)
            fraction = float(np.isin(scl, GOOD_SCL).mean())
            diagnostics.append(
                {
                    "item_id": item["id"],
                    "clear_fraction": fraction,
                    "scene_cloud_percent": item["properties"]["eo:cloud_cover"],
                }
            )
            if fraction >= 0.95:
                chosen = (item, scl, scl_url)
                break
        if chosen is None:
            save_json(OUT / "metadata" / f"{season}_selection.json", diagnostics)
            raise RuntimeError(f"No >=95% locally clear candidate for {season}")
        item, scl, scl_url = chosen
        date = item["properties"]["datetime"][:10].replace("-", "")
        stem = f"jiangning_{date}"
        save_json(OUT / "metadata" / f"{item['id']}.json", item)
        save_json(OUT / "metadata" / f"{season}_selection.json", diagnostics)
        write_tif(
            OUT / "source_clips" / f"{stem}_SCL_20m.tif",
            scl,
            transform20,
            CRS,
            0,
            ["SCL"],
            {"source_url": scl_url, "source_item": item["id"]},
        )
        scl10 = np.repeat(np.repeat(scl, 2, axis=0), 2, axis=1)
        valid = np.isin(scl10, GOOD_SCL)
        converted, conversions = [], {}
        for asset, name in BANDS.items():
            print(f"Downloading {stem} {name}", flush=True)
            raw, nodata, url = read_exact_asset(item, asset, transform, size)
            spec = item["assets"][asset]["raster:bands"][0]
            scale, offset = float(spec["scale"]), float(spec.get("offset", 0))
            write_tif(
                OUT / "source_clips" / f"{stem}_{name}_DN_10m.tif",
                raw,
                transform,
                CRS,
                nodata,
                [name],
                {"source_url": url, "source_item": item["id"], "scale": scale, "offset": offset},
            )
            valid &= raw != nodata
            converted.append(raw.astype("float32") * np.float32(scale) + np.float32(offset))
            conversions[name] = {"scale": scale, "offset": offset, "source_url": url}
        stack = np.stack(converted)
        stack[:, ~valid] = -9999
        write_tif(
            OUT / "prepared" / f"{stem}_reflectance_B3_B4_B8_10m.tif",
            stack,
            transform,
            CRS,
            -9999,
            list(BANDS.values()),
            {
                "units": "surface_reflectance",
                "source_item": item["id"],
                "clear_scl_classes": "4,5,6",
            },
        )
        write_tif(
            OUT / "prepared" / f"{stem}_valid_mask_10m.tif",
            valid.astype("uint8"),
            transform,
            CRS,
            None,
            ["valid_1_invalid_0"],
        )
        common = valid.copy() if common is None else common & valid
        selections.append(
            {
                "season": season,
                "item_id": item["id"],
                "datetime": item["properties"]["datetime"],
                "scene_cloud_percent": item["properties"]["eo:cloud_cover"],
                "valid_fraction": float(valid.mean()),
                "conversions": conversions,
            }
        )
        print(f"Saved {stem}, valid={valid.mean():.2%}", flush=True)
    write_tif(
        OUT / "prepared" / "jiangning_pair_common_valid_mask_10m.tif",
        common.astype("uint8"),
        transform,
        CRS,
        None,
        ["both_dates_valid_1"],
    )
    return {"selections": selections, "common_valid_fraction": float(common.mean())}


def dem(client, site, center):
    transform, size = grid(*center, 30)
    bbox = transform_bounds(CRS, 4326, *bounds_for(transform), densify_pts=21)
    items = search(
        client, f"{site}_dem", {"collections": ["cop-dem-glo-30"], "bbox": list(bbox), "limit": 10}
    )
    if len(items) != 1:
        raise RuntimeError("This download recipe expects a single DEM source tile per AOI")
    item = items[0]
    save_json(OUT / "metadata" / f"{item['id']}.json", item)
    url = https_url(item["assets"]["data"]["href"])
    print(f"Downloading DEM subset: {site}", flush=True)
    with rasterio.open(url) as src:
        w = from_bounds(
            *transform_bounds(CRS, src.crs, *bounds_for(transform), densify_pts=21),
            transform=src.transform,
        )
        x0, y0 = max(0, math.floor(w.col_off) - 2), max(0, math.floor(w.row_off) - 2)
        x1 = min(src.width, math.ceil(w.col_off + w.width) + 2)
        y1 = min(src.height, math.ceil(w.row_off + w.height) + 2)
        window = Window(x0, y0, x1 - x0, y1 - y0)
        raw = src.read(1, window=window)
        native_transform = src.window_transform(window)
        write_tif(
            OUT / "source_clips" / f"{site}_COP30_DSM_native.tif",
            raw,
            native_transform,
            src.crs,
            src.nodata,
            ["Elevation"],
            {
                "source_url": url,
                "source_item": item["id"],
                "units": "metre",
                "vertical_datum": "EGM2008",
            },
        )
        target = np.full((size, size), -9999, dtype="float32")
        reproject(
            raw,
            target,
            src_transform=native_transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform,
            dst_crs=CRS,
            dst_nodata=-9999,
            resampling=Resampling.bilinear,
        )
    write_tif(
        OUT / "prepared" / f"{site}_COP30_DSM_30m.tif",
        target,
        transform,
        CRS,
        -9999,
        ["Elevation"],
        {
            "units": "metre",
            "vertical_datum": "EGM2008",
            "resampling": "bilinear",
            "data_type": "DSM",
        },
    )
    print(f"Saved DEM {site}, elevation={target.min():.1f}..{target.max():.1f} m", flush=True)
    return {
        "site": site,
        "source_item": item["id"],
        "source_url": url,
        "resampling": "bilinear",
        "vertical_datum": "EGM2008",
        "type": "DSM",
    }


def inventory():
    result = []
    for path in sorted(OUT.rglob("*.tif")):
        with rasterio.open(path) as ds:
            a = ds.read(masked=True)
            values = a.compressed()
            if not values.size or not np.all(np.isfinite(values)):
                raise RuntimeError(f"Empty or nonfinite raster: {path}")
            if a.size > 10_000_000:
                raise RuntimeError(f"SDK raster size limit exceeded: {path}")
            result.append(
                {
                    "path": path.relative_to(OUT).as_posix(),
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "shape": [ds.count, ds.height, ds.width],
                    "crs": ds.crs.to_string(),
                    "bounds": list(ds.bounds),
                    "resolution": list(ds.res),
                    "transform": list(ds.transform)[:6],
                    "bands": list(ds.descriptions),
                    "nodata": ds.nodata,
                    "valid_fraction": float(a.count() / a.size),
                    "min": float(values.min()),
                    "max": float(values.max()),
                }
            )
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    regions = []
    for site, center in SITES.items():
        t, _ = grid(*center, 10)
        b = bounds_for(t)
        corners = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]), (b[0], b[1])]
        transformer = Transformer.from_crs(CRS, 4326, always_xy=True)
        ring = [list(transformer.transform(x, y)) for x, y in corners]
        regions.append(
            {
                "type": "Feature",
                "properties": {
                    "site": site,
                    "side_m": SIDE,
                    "analysis_crs": CRS,
                    "center_lon_lat": list(center),
                },
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        )
    save_json(OUT / "aoi.geojson", {"type": "FeatureCollection", "features": regions})
    options = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
        "GDAL_HTTP_TIMEOUT": 45,
        "GDAL_HTTP_MAX_RETRY": 3,
        "GDAL_HTTP_RETRY_DELAY": 2,
    }
    proxy = getproxies().get("https")
    if proxy:
        options["GDAL_HTTP_PROXY"] = proxy
    with httpx.Client(timeout=90, follow_redirects=True) as client, rasterio.Env(**options):
        s2 = sentinel(client)
        dems = [dem(client, site, center) for site, center in SITES.items()]
    files = inventory()
    save_json(
        OUT / "manifest.json",
        {
            "schema": "experiment-raster-download/1",
            "downloaded_utc": datetime.now(timezone.utc).isoformat(),
            "aoi_side_m": SIDE,
            "prepared_crs": CRS,
            "selection_policy": "Top scene cloud-cover candidates within fixed seasonal windows; first >=95% SCL classes 4/5/6 over fixed AOI. No task outcomes used.",
            "sentinel2": s2,
            "dem": dems,
            "files": files,
            "source_metadata_note": "Native-pixel subsets only, not complete satellite scenes or DEM tiles.",
            "task_status": "Data preparation only; not a frozen benchmark or reference answer.",
        },
    )
    print(
        json.dumps(
            {
                "status": "complete",
                "rasters": len(files),
                "total_bytes": sum(f["bytes"] for f in files),
                "path": str(OUT),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
