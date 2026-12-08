# Data provenance and terms

The public bundle includes task text, input catalogs, output contracts, and a manifest with hashes. The original vector and raster input files, frozen reference artifacts, and generated GIS artifacts remain in the authorized local archive. Obtain any data used in a rerun under the relevant source terms.

- Vector inputs include supplied campus, administrative, station, transit-network, and GIS textbook exercise data. The [resource manifest](../benchmark/resources_manifest.csv) records source filenames where available. Public download URLs and acquisition dates were unavailable for several supplied layers.
- Raster inputs include prepared Sentinel-2 L2A reflectance imagery, paired scene-classification masks, Copernicus DEM-derived DSM subsets, and supplied textbook rasters. [Source manifests](../benchmark/provenance) describe scene and tile provenance.
- Tasks 41–50 use supplied textbook exercises. The independent implementations were written using the input files and task requirements. The original exercise result folders were excluded.

The frozen reference artifacts are author-generated comparison targets. The [reference workflow source](reference) and [runner](../reference_workflows) recreate them using authorized data.

The MIT license covers the repository's study code. Dataset permissions remain with the respective rightsholders.
