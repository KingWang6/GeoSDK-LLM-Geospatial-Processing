import os
import math
import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point
from shapely.ops import unary_union


ROADS_PATH = "inputs/resource_000.gpkg"
CAMPUS_PATH = "inputs/resource_001.gpkg"
SPORTS_PATH = "inputs/resource_002.gpkg"
OUT_PATH = "outputs/result.gpkg"


def iter_line_parts(geom):
    """Yield (original_part_index, LineString) for line components."""
    if geom is None or geom.is_empty:
        return

    gt = geom.geom_type
    if gt == "LineString":
        yield 0, geom
    elif gt == "MultiLineString":
        for i, part in enumerate(geom.geoms):
            yield i, part
    elif gt == "GeometryCollection":
        idx = 0
        for sub in geom.geoms:
            for _, line in iter_line_parts(sub):
                yield idx, line
                idx += 1


def extract_lines_from_geom(geom):
    """Extract all LineString pieces from a shapely geometry."""
    if geom is None or geom.is_empty:
        return []

    gt = geom.geom_type
    if gt == "LineString":
        return [geom]
    if gt == "LinearRing":
        return [LineString(list(geom.coords))]
    if gt in ("MultiLineString", "GeometryCollection"):
        result = []
        for sub in geom.geoms:
            result.extend(extract_lines_from_geom(sub))
        return result
    return []


def segment_fragments(p0, p1, poly_union, cum_distance, seg_len):
    """
    Intersect one original line segment with the zone union.
    Return fragments as (global_start_distance, global_end_distance, LineString)
    ordered along the original segment direction.
    """
    if seg_len <= 1e-12 or poly_union is None or poly_union.is_empty:
        return []

    seg = LineString([p0, p1])

    if poly_union.covers(seg):
        return [(cum_distance, cum_distance + seg_len, seg)]

    if poly_union.disjoint(seg):
        return []

    inter = seg.intersection(poly_union)
    line_parts = extract_lines_from_geom(inter)

    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    den = dx * dx + dy * dy
    if den <= 0.0:
        return []

    frags = []
    for line in line_parts:
        coords = list(line.coords)
        if len(coords) < 2:
            continue

        ts = []
        for x, y in coords:
            t = ((x - p0[0]) * dx + (y - p0[1]) * dy) / den
            ts.append(t)

        tmin = max(0.0, min(ts))
        tmax = min(1.0, max(ts))

        if tmax - tmin <= 1e-12:
            continue

        q0 = (p0[0] + dx * tmin, p0[1] + dy * tmin)
        q1 = (p0[0] + dx * tmax, p0[1] + dy * tmax)

        if math.hypot(q1[0] - q0[0], q1[1] - q0[1]) <= 1e-12:
            continue

        frag_line = LineString([q0, q1])
        gstart = cum_distance + tmin * seg_len
        gend = cum_distance + tmax * seg_len
        frags.append((gstart, gend, frag_line))

    frags.sort(key=lambda item: item[0])
    return frags


def clip_line_to_polygon(line, poly_union):
    """
    Clip a single LineString to the zone union, preserving original direction,
    retraced segments, and self-intersections. Split only when the line leaves
    the zone and re-enters later.
    """
    coords = list(line.coords)
    if len(coords) < 2 or poly_union is None or poly_union.is_empty:
        return []

    traversals = []

    current_coords = None
    current_start = 0.0
    current_end = 0.0

    cum = 0.0
    for i in range(1, len(coords)):
        p0 = coords[i - 1]
        p1 = coords[i]
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])

        if seg_len > 1e-12:
            frags = segment_fragments(p0, p1, poly_union, cum, seg_len)

            for gstart, gend, frag_line in frags:
                fcoords = list(frag_line.coords)
                if not fcoords:
                    continue

                if current_coords is None:
                    current_coords = fcoords[:]
                    current_start = gstart
                    current_end = gend
                else:
                    # Contiguous in-zone fragments are merged.
                    if gstart <= current_end + 1e-8:
                        dx = fcoords[0][0] - current_coords[-1][0]
                        dy = fcoords[0][1] - current_coords[-1][1]

                        if math.hypot(dx, dy) <= 1e-7:
                            current_coords.extend(fcoords[1:])
                        else:
                            current_coords.extend(fcoords)

                        current_end = max(current_end, gend)
                    else:
                        if current_end - current_start > 1e-9:
                            traversals.append(
                                (
                                    LineString(current_coords),
                                    current_start,
                                    current_end,
                                )
                            )

                        current_coords = fcoords[:]
                        current_start = gstart
                        current_end = gend

        cum += seg_len

    if current_coords is not None and current_end - current_start > 1e-9:
        traversals.append(
            (LineString(current_coords), current_start, current_end)
        )

    return traversals


def sample_line(line, spacing):
    """Sample a LineString every spacing metres, including both endpoints once."""
    length = line.length

    if length <= 1e-12:
        return [(0.0, Point(line.coords[0]))]

    distances = []
    d = 0.0
    while d < length - 1e-9:
        distances.append(d)
        d += spacing

    if not distances or abs(distances[-1] - length) > 1e-9:
        distances.append(length)

    samples = []
    for d in distances:
        if d < 0.0:
            d = 0.0
        elif d > length:
            d = length

        samples.append((float(d), line.interpolate(d)))

    return samples


def nearest_sport(point, sports_list):
    """Return (sport_id, distance_m) nearest to point, tie by sport_id."""
    best_sid = None
    best_dist = None

    for sid, geom in sports_list:
        if geom is None or geom.is_empty:
            continue

        try:
            dist = point.distance(geom)
        except Exception:
            continue

        if best_dist is None:
            best_sid = sid
            best_dist = dist
        else:
            if dist < best_dist - 1e-9:
                best_sid = sid
                best_dist = dist
            elif abs(dist - best_dist) <= 1e-9 and sid < best_sid:
                best_sid = sid
                best_dist = dist

    return best_sid, best_dist


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

    roads = gpd.read_file(ROADS_PATH)
    campus = gpd.read_file(CAMPUS_PATH)
    sports = gpd.read_file(SPORTS_PATH)

    roads = roads.to_crs("EPSG:32650")
    campus = campus.to_crs("EPSG:32650")
    sports = sports.to_crs("EPSG:32650")

    if len(campus):
        campus_union = unary_union(campus.geometry.tolist())
    else:
        campus_union = None

    sports_list = [(sid, geom) for sid, geom in enumerate(sports.geometry)]

    rows = []
    geometries = []

    if campus_union is not None and not campus_union.is_empty:
        for source_id, road_geom in enumerate(roads.geometry):
            if road_geom is None or road_geom.is_empty:
                continue

            traversals = []

            for orig_part_idx, orig_line in iter_line_parts(road_geom):
                if orig_line is None or orig_line.is_empty:
                    continue

                clipped = clip_line_to_polygon(orig_line, campus_union)

                for clipped_line, orig_start, orig_end in clipped:
                    if clipped_line.length <= 1e-9:
                        continue

                    start = clipped_line.coords[0]
                    end = clipped_line.coords[-1]

                    traversals.append(
                        {
                            "line": clipped_line,
                            "orig_part": orig_part_idx,
                            "orig_start": orig_start,
                            "orig_end": orig_end,
                            "start_x": start[0],
                            "start_y": start[1],
                            "end_x": end[0],
                            "end_y": end[1],
                        }
                    )

            # Sort clipped traversals by oriented endpoint tuple, then original
            # part index and original chainage. part_id is zero-based per source.
            traversals.sort(
                key=lambda tr: (
                    tr["start_x"],
                    tr["start_y"],
                    tr["end_x"],
                    tr["end_y"],
                    tr["orig_part"],
                    tr["orig_start"],
                    tr["orig_end"],
                )
            )

            for part_id, tr in enumerate(traversals):
                for chainage_m, point in sample_line(tr["line"], 25.0):
                    sport_id, distance_m = nearest_sport(point, sports_list)

                    rows.append(
                        {
                            "source_id": int(source_id),
                            "part_id": int(part_id),
                            "chainage_m": float(chainage_m),
                            "sport_id": sport_id,
                            "distance_m": distance_m,
                        }
                    )
                    geometries.append(point)

    if rows:
        df = pd.DataFrame(rows, columns=[
            "source_id",
            "part_id",
            "chainage_m",
            "sport_id",
            "distance_m",
        ])

        df["source_id"] = df["source_id"].astype("int64")
        df["part_id"] = df["part_id"].astype("int64")
        df["chainage_m"] = df["chainage_m"].astype("float64")
        df["distance_m"] = df["distance_m"].astype("float64")

        if df["sport_id"].notna().all():
            df["sport_id"] = df["sport_id"].astype("int64")
        else:
            df["sport_id"] = df["sport_id"].astype("Int64")

        gdf = gpd.GeoDataFrame(df, geometry=geometries, crs="EPSG:32650")
    else:
        df = pd.DataFrame(
            {
                "source_id": pd.Series(dtype="int64"),
                "part_id": pd.Series(dtype="int64"),
                "chainage_m": pd.Series(dtype="float64"),
                "sport_id": pd.Series(dtype="int64"),
                "distance_m": pd.Series(dtype="float64"),
            }
        )
        gdf = gpd.GeoDataFrame(df, geometry=[], crs="EPSG:32650")

    gdf = gdf[
        [
            "source_id",
            "part_id",
            "chainage_m",
            "sport_id",
            "distance_m",
            "geometry",
        ]
    ]

    gdf.to_file(OUT_PATH, layer="result", driver="GPKG", index=False)


if __name__ == "__main__":
    main()