```python
# Read inputs
dsm_nj = read_raster('dsm_nj')
dsm_hs = read_raster('dsm_hs')

# --- Jiangning (dsm_nj) ---
# relief_11 = focal_max(11) - focal_min(11)
focal_max_nj = raster_focal(dsm_nj, statistic='max', size=11)
focal_min_nj = raster_focal(dsm_nj, statistic='min', size=11)
relief_nj = subtract_rasters(focal_max_nj, focal_min_nj)
relief_nj = rename_bands(relief_nj, names=['relief_11'])

# local_deviation_11 = center - focal_mean(11)
focal_mean_nj = raster_focal(dsm_nj, statistic='mean', size=11)
local_dev_nj = subtract_rasters(dsm_nj, focal_mean_nj)
local_dev_nj = rename_bands(local_dev_nj, names=['local_deviation_11'])

# Stack into dual-band raster
result_nj = raster_stack(relief_nj, local_dev_nj)

# --- Huangshan (dsm_hs) ---
# relief_11 = focal_max(11) - focal_min(11)
focal_max_hs = raster_focal(dsm_hs, statistic='max', size=11)
focal_min_hs = raster_focal(dsm_hs, statistic='min', size=11)
relief_hs = subtract_rasters(focal_max_hs, focal_min_hs)
relief_hs = rename_bands(relief_hs, names=['relief_11'])

# local_deviation_11 = center - focal_mean(11)
focal_mean_hs = raster_focal(dsm_hs, statistic='mean', size=11)
local_dev_hs = subtract_rasters(dsm_hs, focal_mean_hs)
local_dev_hs = rename_bands(local_dev_hs, names=['local_deviation_11'])

# Stack into dual-band raster
result_hs = raster_stack(relief_hs, local_dev_hs)

# Output named results
result = outputs(names=['jiangning', 'huangshan'], values=[result_nj, result_hs])
```

**Explanation:**

1. **`raster_focal` with `size=11`** automatically invalidates the outermost 5-pixel border (half of 11−1 = 5) and any pixel whose 11×11 window contains a NoData neighbor — exactly matching the requirement.

2. **`relief_11`** = focal max − focal min over the 11×11 window (range of elevations within the window).

3. **`local_deviation_11`** = original center elevation − focal mean over the 11×11 window (deviation from local average).

4. **`subtract_rasters`** propagates masks from both operands, so NoData regions are preserved consistently.

5. Each area is processed independently on its own grid (no cross-area pixel subtraction), and the final stack preserves the original CRS (EPSG:32650) and grid geometry.