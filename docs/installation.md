# Installation

Use Python 3.12. Run the commands from the repository root. The paired statistics and failure summary use the standard library and can run before GIS setup.

```sh
python -m venv .venv
python -m pip install -r requirements.txt
```

In the second command use the virtual environment's Python. On Windows that executable is `.venv\Scripts\python.exe`. On macOS and Linux it is `.venv/bin/python`. The Conda equivalent is `conda env create -f environment.yml` from the repository root. For dependency resolution against the recorded project lock file, use `uv sync --extra gis --extra service`.

The archived environments under [provenance/runs](../provenance/runs) give per-run Python, package, GDAL, PROJ, and GEOS information where recorded. Local and provider credentials are configured by environment variables named in [models.yaml](../configs/models.yaml). No credentials are needed to audit archived scores, run independent references or replay the mechanism cases.

Run `geosdk serve --help` for options to start the GeoSDK HTTP API with a resource catalog.
