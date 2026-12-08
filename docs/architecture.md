# Architecture

GeoSDK uses [language.py](../src/geosdk/language.py) to constrain Python-style syntax and [sdk.py](../src/geosdk/sdk.py) to bind documented GIS calls to nodes. [registry.py](../src/geosdk/registry.py) and [extended_contracts.py](../src/geosdk/extended_contracts.py) describe operator inputs and parameter models. [validation.py](../src/geosdk/validation.py) checks graph dependencies and catalog resource constraints. [runtime.py](../src/geosdk/runtime.py) schedules output dependencies, executes GIS kernels, and writes the declared outputs.

The Eager Python arm uses the [functional GIS package](../src/functional_gis_baseline) to bind call signatures to immediate GIS computations over materialized data. Direct Python uses the underlying Python GIS libraries. The run controller and evaluator are under [geosdk_experiments](../src/geosdk_experiments).

The registries in [operations](../operations) cover the 59 shared operators and two language helpers per method. GeoSDK's JSON parameter schemas validate graph nodes. The stored language specification describes the source-call interface, which can express a graph parameter through a positional argument or Python-style method.

Each archived run links to a hash-checked Python controller snapshot in [provenance/run_index.json](../provenance/run_index.json). The packaged development source supports the reproduction tools and the mechanism replay. Historical runs used several frozen snapshots. Public copies of plan metadata and logs substitute local path and endpoint placeholders, so their file hashes can differ from the archived originals. The original plan digest is retained alongside the public copy.
