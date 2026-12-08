"""Run a functional baseline script with the frozen GIS function namespace."""

import json
import runpy
import sys
from pathlib import Path


def main():
    request = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path("/request")
    output = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path("/outputs")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from functional_gis_baseline.api import FunctionalGIS
    from functional_gis_baseline.catalog import Catalog

    gis = FunctionalGIS(Catalog.from_file(request / "catalog.json"))
    namespace = runpy.run_path(str(request / "program.py"), init_globals=gis.namespace())
    if "result" not in namespace:
        raise RuntimeError("Assign the final materialized value to 'result'.")
    result = namespace["result"]
    report = gis.write_result(result, output / ("result" + gis.output_suffix(result)))
    print(
        json.dumps(
            {
                "execution_mode": report["execution_mode"],
                "execution_elapsed_s": report["elapsed_s"],
                "operation_count": len(report["trace"]),
            }
        )
    )


if __name__ == "__main__":
    main()
