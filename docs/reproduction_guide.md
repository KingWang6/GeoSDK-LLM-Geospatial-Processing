# Reproduction guide

## Audit archived findings

Run `python scripts/paired_statistics.py --output recomputed_statistics` to reproduce Tables 4–6 from the [episode-level scores](../results/main_results.csv). [Method accuracy](../results/method_accuracy.csv) gives the pooled accuracies and their intervals for Table 4. [Paired comparisons](../results/paired_comparisons.csv) gives the model-task outcomes used to compute the per-model counts in Table 4. [Paired statistics](../results/statistical_results.csv) gives the pooled paired counts and differences for Table 5 and the Holm-adjusted p-values for Table 6.

The 95% percentile intervals use 20,000 draws with seed `20261208`. Each draw samples 50 task IDs with replacement. Pooled intervals keep all three models together within each sampled task, and each comparison uses the same sampled tasks for both methods. Rates and interval limits in the CSVs are proportions. Related tasks can share datasets.

The two-sided exact McNemar test uses the discordant counts. Holm correction covers the nine tests formed by three method comparisons and three models. The pooled p-values treat model-task pairs as independent and are descriptive. Their Holm-adjusted field is blank.

Run `python scripts/analyze_failures.py` to summarize primary outcome stages.

The [main results ledger](../results/main_results.csv) references the archived requests, programs, execution logs, and evaluations. System messages include task-specific context. [prompt_index.csv](../prompts/prompt_index.csv) connects each request to its full system text by SHA-256. The model identifiers describe the recorded endpoint assignments. Provider build identifiers and server-side quantization for the API aliases are unavailable.

## Obtain authorized inputs

Use the identifiers, hashes, and expected destinations in [resources_manifest.csv](../benchmark/resources_manifest.csv). [Data provenance](../benchmark/provenance) records available original source URLs and processing metadata. Several supplied vector and textbook inputs have no recorded public download link. A complete frozen bundle requires an authorized copy of the original prepared files and references. The included `reproduction/bundle/bundle.json` retains the hashes of those files.

The archived [satellite and DSM preparation script](../scripts/download_experiment_rasters.py) describes data selection, clipping, scaling, masking, and reprojection and can fetch fresh raster subsets. Use the recorded source item IDs and prepared-file hashes to identify the exact benchmark inputs.

## Recreate and score analytical outputs

The following commands use an authorized bundle at `/path/to/bundle`. Task 26 is shown for a targeted check. Omit `--tasks` to recreate all fifty references.

```sh
python reference_workflows/run_reference.py --bundle /path/to/bundle --output runs/reference --tasks 26
python scripts/evaluate_results.py artifact 26 runs/reference/26/result.gpkg /path/to/bundle/private/26/result.gpkg
python scripts/run_mechanism_experiments.py --bundle /path/to/bundle --output runs/mechanism.json
```

The first command creates reference artifacts independently of GeoSDK and the model-generated programs. The evaluator compares values and structure under the frozen output contract. Generated programs are archival analysis inputs. Review them and use a disposable or otherwise isolated environment when executing them.

Use the replay command above with an authorized bundle. The [original mechanism probe](../experiments/mechanism_experiments/original_probe.py) and [historical run plans](../provenance/runs) retain the paths used when the experiments were recorded.

## Generate a new benchmark run

```sh
python scripts/run_benchmark.py deepseek --bundle /path/to/bundle --output runs/deepseek-plan
```

This command prepares a 150-episode plan with no model calls. To run a fresh plan, set the appropriate API-key variable and add `--execute`, using a new output directory. Qwen also requires `--base-url` or `GEOSDK_BASE_URL`. The current plan generator uses the packaged source. Use the archived requests, controller snapshots, and per-run environment files to audit historical behavior. A provider serving a different checkpoint behind the same alias may return different programs.

For a completed run, pass its directory and a new evaluation directory as positional arguments.

```sh
python scripts/evaluate_results.py run runs/deepseek runs/deepseek-scored
```
