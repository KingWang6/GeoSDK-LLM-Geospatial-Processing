# Independent reference workflows

The shared [reference source files](../reproduction/reference) implement the independent GIS calculations. The runner dispatches by unified task number and writes the same result types expected by the contract.

| Task IDs | Implementation |
| --- | --- |
| 01–12 and 33–40 | [Regional reference](../reproduction/reference/region_reference.py) |
| 13–16 | [Raster patch reference](../reproduction/reference/reference_patch_tasks.py) |
| 17–20 | [Line sampling reference](../reproduction/reference/reference_line_tasks.py) |
| 21–26 | [Vector reference](../reproduction/reference/reference_vector_tasks.py) |
| 27–32 | [Raster statistics reference](../reproduction/reference/reference_raster_tasks.py) |
| 41–50 | [Textbook reference](../reproduction/reference/reference_textbook_tasks.py) |

See the [reproduction guide](../docs/reproduction_guide.md) for the commands and data requirements.
