"""Immediate GIS execution over arrays and frames."""

from types import SimpleNamespace

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask, geometry_window
from rasterio.windows import transform as window_transform
from shapely import buffer as planar_buffer
from shapely.geometry import mapping

from .analysis_kernels import execute_extended
from .errors import BaselineError
from .raster_kernels import execute_extension
from .values import RasterValue


def describe_raster(path):
    with rasterio.open(path) as ds:
        return {
            "bands": [v or f"band_{i}" for i, v in enumerate(ds.descriptions, 1)],
            "crs": ds.crs.to_string() if ds.crs else None,
            "width": ds.width,
            "height": ds.height,
            "transform": list(ds.transform)[:6],
        }


def describe_vector(path):
    frame = gpd.read_file(path, engine="pyogrio")
    return {
        "crs": frame.crs.to_string() if frame.crs else None,
        "geometry_types": sorted(set(frame.geom_type.dropna())),
        "fields": [c for c in frame.columns if c != frame.geometry.name],
    }


def _binary(name, image, other):
    if isinstance(other, RasterValue):
        other = other.data
    with np.errstate(all="ignore"):
        funcs = {
            "add": np.ma.add,
            "subtract": np.ma.subtract,
            "multiply": np.ma.multiply,
            "divide": np.ma.divide,
        }
        data = np.ma.masked_invalid(funcs[name](image.data, other))
    return RasterValue(data, image.transform, image.crs, image.bands)


def _clip(image, zones, all_touched):
    shapes = [mapping(g) for g in zones.geometry if not g.is_empty]
    if not shapes:
        raise BaselineError("SPATIAL_OVERLAP", "Clip has no nonempty zones")
    height, width = image.data.shape[1:]
    try:
        window = geometry_window(
            SimpleNamespace(transform=image.transform, width=width, height=height), shapes
        )
    except rasterio.errors.WindowError as exc:
        raise BaselineError("SPATIAL_OVERLAP", "Clip geometries do not overlap the raster") from exc
    rows, cols = window.toslices()
    transform = window_transform(window, image.transform)
    data = image.data[:, rows, cols].copy()
    outside = geometry_mask(
        shapes, out_shape=data.shape[1:], transform=transform, all_touched=all_touched
    )
    data.mask = np.ma.getmaskarray(data) | outside[np.newaxis, :, :]
    return RasterValue(data, transform, image.crs, image.bands)


def _zonal(image, zones, params):
    band = image.data[image.bands.index(params["band"])]
    result = zones.copy()
    stats = {name: [] for name in params["statistics"]}
    for geom in zones.geometry:
        if geom.is_empty:
            values = np.array([], dtype="float64")
        else:
            inside = geometry_mask(
                [mapping(geom)],
                out_shape=band.shape,
                transform=image.transform,
                all_touched=params["all_touched"],
                invert=True,
            )
            values = band.data[inside & ~np.ma.getmaskarray(band)]
        for name in stats:
            if name == "count":
                number = int(values.size)
            elif values.size == 0:
                number = None
            else:
                number = float(
                    {"sum": np.sum, "mean": np.mean, "min": np.min, "max": np.max}[name](values)
                )
            stats[name].append(number)
    for name, values in stats.items():
        result[f"{params['prefix']}_{name}"] = values
    return result


def _load(catalog, resource_id, kind, max_cells):
    resource = catalog.get(resource_id)
    if resource.type != kind:
        raise BaselineError(
            "RESOURCE_TYPE", "Registered resource has the wrong data type", resource_id=resource_id
        )
    path = catalog.path(resource_id)
    if kind == "Raster":
        if describe_raster(path) != resource.raster.model_dump(mode="json"):
            raise BaselineError(
                "METADATA_MISMATCH", "Raster metadata differs from catalog", resource_id=resource_id
            )
        with rasterio.open(path) as dataset:
            if dataset.width * dataset.height * dataset.count > max_cells:
                raise BaselineError(
                    "CELL_LIMIT", "Raster exceeds the cell limit", max_cells=max_cells
                )
            data = np.ma.masked_invalid(dataset.read(masked=True).astype("float64"))
            return RasterValue(data, dataset.transform, dataset.crs, resource.raster.bands)

    frame = gpd.read_file(path, engine="pyogrio")
    expected = resource.vector
    if (
        (frame.crs.to_string() if frame.crs else None) != expected.crs
        or sorted(set(frame.geom_type.dropna())) != sorted(expected.geometry_types)
        or [name for name in frame.columns if name != frame.geometry.name] != expected.fields
    ):
        raise BaselineError(
            "METADATA_MISMATCH", "Vector metadata differs from catalog", resource_id=resource_id
        )
    return frame


def execute(name, inputs, params, catalog, max_cells):
    if name in ("raster.load", "vector.load"):
        return _load(catalog, params["resource_id"], name.split(".")[0].title(), max_cells)
    if name in ("raster.select", "raster.rename"):
        image = inputs["image"]
        bands = params["names"]
        data = image.data
        if name == "raster.select":
            data = data[[image.bands.index(band) for band in bands]]
        return RasterValue(data, image.transform, image.crs, bands)
    if name in ("raster.add", "raster.subtract", "raster.multiply", "raster.divide"):
        other = inputs.get("other", params["scalar"])
        return _binary(name.split(".")[1], inputs["image"], other)
    if name == "raster.clip":
        return _clip(inputs["image"], inputs["zones"], params["all_touched"])
    if name == "statistics.zonal":
        return _zonal(inputs["image"], inputs["zones"], params)
    if name == "vector.select":
        collection = inputs["collection"]
        return collection[params["names"] + [collection.geometry.name]].copy()
    if name == "vector.reproject":
        return inputs["collection"].to_crs(params["crs"])
    if name == "vector.buffer":
        result = inputs["collection"].copy()
        result.geometry = planar_buffer(result.geometry.array, params["distance"], quad_segs=16)
        return result
    result = execute_extended(name, inputs, params)
    if result is NotImplemented:
        result = execute_extension(name, inputs, params)
    if result is NotImplemented:
        raise BaselineError("UNKNOWN_OPERATION", "GIS operation is unavailable", operation=name)
    return result
