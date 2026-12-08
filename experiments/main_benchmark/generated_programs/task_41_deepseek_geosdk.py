blocks = geo.vector("blocks")
parcels = geo.vector("parcels")

code1_parcels = parcels.filter("landuse", "eq", 1)
blocks_area = blocks.measure("block_area_m2", "area")
blocks_with_count = blocks_area.spatial_count(code1_parcels, field="code1_count")
result = blocks_with_count.select_properties("source_id", "block_area_m2", "code1_count")