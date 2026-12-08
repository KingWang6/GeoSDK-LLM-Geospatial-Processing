# GeoSDK LLM Geospatial Processing

This repository accompanies the GeoSDK study of first-generation program correctness on 50 GIS tasks spanning vector, raster, and integrated analysis. It provides the 450 archived programs and their requests, execution logs, raw and final evaluations, independent reference implementations, and the two-task mechanism experiment.

| Method | Final correct episodes | Accuracy |
| --- | ---: | ---: |
| Direct Python | 102 / 150 | 68% |
| Eager Python | 129 / 150 | 86% |
| GeoSDK | 138 / 150 | 92% |

## Audit the study

- [Episode-level ledger](results/main_results.csv) links to the generated program, request, execution outcome, and evaluation for each episode.
- [Method accuracies and confidence intervals](results/method_accuracy.csv), [paired outcomes](results/paired_comparisons.csv), and [paired statistics](results/statistical_results.csv) are reproducible with standard Python.
- [Benchmark tasks](benchmark/tasks), [output contracts](benchmark/output_contracts), [resource manifest](benchmark/resources_manifest.csv), and [prompt index](prompts/prompt_index.csv) document the inputs to the models.
- [Source code](src), [version provenance](provenance/run_index.json), and [independent reference workflows](reference_workflows) document the implementation.
- [Mechanism programs and logs](experiments/mechanism_experiments) and [failure cases](results/failure_analysis.csv) support the qualitative analysis.

```sh
python scripts/paired_statistics.py --output recomputed_statistics
python scripts/analyze_failures.py
```

## Repository layout

| Directory | Contents |
| --- | --- |
| [`benchmark/`](benchmark) | Fifty task descriptions, output contracts, and a resource manifest with source metadata and checksums. |
| [`configs/`](configs) | Model request settings, benchmark execution settings, and evaluation settings. |
| [`data/`](data) | Example catalog for the GeoSDK service, with paths to the prepared input files. |
| [`docs/`](docs) | Installation, architecture, and reproduction guides, plus the journal supplement index and Figure S1. |
| [`examples/`](examples) | Small examples of the native Python SDK and the restricted GeoSDK language. |
| [`experiments/`](experiments) | Archived model-generated programs, requests, execution logs, and evaluations. Also includes the Task 26 and 39 mechanism programs and logs. |
| [`operations/`](operations) | GeoSDK and Eager Python operation registries, call signatures, and parameter schemas. |
| [`prompts/`](prompts) | Exact system prompt variants and an index linking each episode to its request and system prompt hash. |
| [`provenance/`](provenance) | Historical run plans, environments, digests, and frozen controller snapshots. |
| [`reference_workflows/`](reference_workflows) | Entry point and task-to-implementation mapping for regenerating the independent reference outputs. |
| [`reproduction/`](reproduction) | Frozen task-bundle metadata, protocol files, independent reference implementations, and supporting experiment scripts. |
| [`results/`](results) | Episode-level scores, paired comparisons and statistics, and summaries of representative failures and mechanism results. |
| [`schemas/`](schemas) | Core GeoSDK contracts for resource catalogs, computational graphs, the restricted language, and operations. |
| [`scripts/`](scripts) | Entry points for planning and running the benchmark, evaluating outputs, reproducing statistics, analyzing failures, and replaying the mechanism experiments. |
| [`src/`](src) | GeoSDK, the Eager Python baseline, and the benchmark execution and evaluation packages. |

See [installation](docs/installation.md), [reproduction](docs/reproduction_guide.md), [architecture](docs/architecture.md), and [journal supplements](docs/supplementary_materials.md). Artifact-level reproduction requires authorized GIS inputs. See [data provenance and terms](reproduction/DATA_LICENSE.md).
