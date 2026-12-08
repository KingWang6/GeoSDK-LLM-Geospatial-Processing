campus = read_vector("campus")
green = read_vector("green")
roads = read_vector("campus_roads")

campus_utm = reproject_vector(campus, crs="EPSG:32650")
green_utm = reproject_vector(green, crs="EPSG:32650")
roads_utm = reproject_vector(roads, crs="EPSG:32650")

roads_in = clip_vector(roads_utm, campus_utm)
roads_in = vector_measure(roads_in, field="total_m", metric="length")
roads_in = vector_filter(roads_in, field="total_m", predicate="gt", value=0.0)

green_in = clip_vector(green_utm, campus_utm)
green_union = vector_dissolve(green_in, by=[])
green_buffer = buffer_vector(green_union, distance=50.0)

near_parts = clip_vector(roads_in, green_buffer)
near_parts = vector_measure(near_parts, field="near_green_m", metric="length")

result = vector_join(
    roads_in,
    near_parts,
    on=["source_id"],
    fields=["near_green_m"],
)

result = vector_calculate(
    result,
    field="outside_m",
    operation="subtract",
    left="total_m",
    right="near_green_m",
)

result = vector_calculate(
    result,
    field="near_ratio",
    operation="divide",
    left="near_green_m",
    right="total_m",
)

result = select_fields(
    result,
    names=["source_id", "total_m", "near_green_m", "outside_m", "near_ratio"],
)