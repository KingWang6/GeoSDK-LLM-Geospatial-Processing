may = geo.raster("img_may")
may_b8 = may.select("B8")
may_b4 = may.select("B4")
may_num = may_b8.subtract(may_b4)
may_den = may_b8.add(may_b4)
may_den_ok = may_den.abs().compare("gt", 0.000001)
may_ndvi = may_num.divide(may_den).mask(may_den_ok).rename("ndvi")

nov = geo.raster("img_nov")
nov_b8 = nov.select("B8")
nov_b4 = nov.select("B4")
nov_num = nov_b8.subtract(nov_b4)
nov_den = nov_b8.add(nov_b4)
nov_den_ok = nov_den.abs().compare("gt", 0.000001)
nov_ndvi = nov_num.divide(nov_den).mask(nov_den_ok).rename("ndvi")

pair_cond = geo.raster("mask_pair").select("both_dates_valid_1").compare("eq", 1).rename("pair_cond")
diff = nov_ndvi.subtract(may_ndvi).mask(pair_cond).rename("ndvi_diff")

dec = diff.compare("le", -0.2).rename("dec")
inc = diff.compare("ge", 0.2).rename("inc")
valid = diff.abs().compare("ge", 0.0).rename("valid")
stable = valid.subtract(dec).subtract(inc).rename("stable")

dec_cells = diff.mask(dec).rename("dec_cells")
inc_cells = diff.mask(inc).rename("inc_cells")
stable_cells = diff.mask(stable).rename("stable_cells")

aoi = geo.vector("aoi_nj").reproject("EPSG:32650")
grids = aoi.grid(columns=2, rows=2, field="grid_id")

z_pair = geo.zonal_statistics_centers(diff, grids, band="ndvi_diff", statistics=["count"], prefix="n_pair")
z_dec = geo.zonal_statistics_centers(dec_cells, grids, band="dec_cells", statistics=["count"], prefix="n_decrease")
z_stable = geo.zonal_statistics_centers(stable_cells, grids, band="stable_cells", statistics=["count"], prefix="n_stable")
z_inc = geo.zonal_statistics_centers(inc_cells, grids, band="inc_cells", statistics=["count"], prefix="n_increase")

pair_tab = z_pair.select_properties("grid_id", "n_pair_count")
dec_tab = z_dec.select_properties("grid_id", "n_decrease_count")
stable_tab = z_stable.select_properties("grid_id", "n_stable_count")
inc_tab = z_inc.select_properties("grid_id", "n_increase_count")

joined1 = pair_tab.join(dec_tab, on=["grid_id"], fields=["n_decrease_count"])
joined2 = joined1.join(stable_tab, on=["grid_id"], fields=["n_stable_count"])
joined3 = joined2.join(inc_tab, on=["grid_id"], fields=["n_increase_count"])

renamed = joined3.rename_properties(["n_pair_count", "n_decrease_count", "n_stable_count", "n_increase_count"], ["n_pair", "n_decrease", "n_stable", "n_increase"])
result = renamed.select_properties("grid_id", "n_pair", "n_decrease", "n_stable", "n_increase")