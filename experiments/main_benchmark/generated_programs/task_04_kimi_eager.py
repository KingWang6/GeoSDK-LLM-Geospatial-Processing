# 读取输入
district = read_vector('district')
metro = read_vector('metro')
bus_stops = read_vector('bus_stops')

# 投影到 EPSG:32650（米单位）
district_32650 = reproject_vector(district, crs='EPSG:32650')
metro_32650 = reproject_vector(metro, crs='EPSG:32650')
bus_32650 = reproject_vector(bus_stops, crs='EPSG:32650')

# 生成缓冲并消除同类重复覆盖，每类保留一条（可含多部分）
bus_buffered = buffer_vector(bus_32650, distance=300)
metro_buffered = buffer_vector(metro_32650, distance=800)

bus_union = vector_dissolve(bus_buffered)
metro_union = vector_dissolve(metro_buffered)

# 将缓冲范围限制在江宁边界内
bus_clip = clip_vector(bus_union, district_32650)
metro_clip = clip_vector(metro_union, district_32650)

# 计算四类互斥区域
bus_only = vector_difference(bus_clip, metro_clip)
metro_only = vector_difference(metro_clip, bus_clip)
both = clip_vector(bus_clip, metro_clip)
buffers_union = vector_concat(bus_clip, metro_clip)
neither = vector_difference(district_32650, buffers_union)

# 标注类别
bus_only = vector_set_property(bus_only, field='category', value='bus_only')
metro_only = vector_set_property(metro_only, field='category', value='metro_only')
both = vector_set_property(both, field='category', value='both')
neither = vector_set_property(neither, field='category', value='neither')

# 合并四类
regions = vector_concat(
    vector_concat(
        vector_concat(bus_only, metro_only),
        both
    ),
    neither
)

# 计算各类面积
regions = vector_measure(regions, field='area_m2', metric='area')

# 计算区界总面积并求占比
district_measured = vector_measure(district_32650, field='district_area', metric='area')
total_area = district_measured['district_area'].iloc[0]

regions = vector_calculate(
    regions,
    field='district_ratio',
    operation='divide',
    left='area_m2',
    right=total_area
)

# 确保四个类别都存在，空类别保留零面积与零比例、空几何
regions = vector_complete(
    regions,
    field='category',
    values=['bus_only', 'metro_only', 'both', 'neither'],
    zero_fields=['area_m2', 'district_ratio']
)

# 仅保留要求的字段
result = select_fields(regions, names=['category', 'area_m2', 'district_ratio'])