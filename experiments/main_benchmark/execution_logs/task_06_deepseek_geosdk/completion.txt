metro = geo.vector('metro')
metro_utm = metro.reproject('EPSG:32650')
neighbors = metro_utm.nearest(metro_utm, k=3, id_field='source_id', exclude_self=True, prefix='nearest', connections=True)
result = neighbors.rename_properties(['source_id', 'nearest_id', 'nearest_rank', 'nearest_distance'], ['from_id', 'to_id', 'rank', 'distance_m'])