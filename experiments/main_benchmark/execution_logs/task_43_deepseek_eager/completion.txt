districts = read_vector("districts")
offices = read_vector("offices")

counted = vector_spatial_count(districts, offices, field="office_count")
measured = vector_measure(counted, field="area_m2", metric="area")
result = select_fields(measured, names=["source_id", "area_m2", "office_count"])