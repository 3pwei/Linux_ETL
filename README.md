# Automated Climate Data Ingestion Pipeline (Linux_ETL)

A modernized Python data-ingestion workflow for ERA5-Land hourly climate data, based on historical Linux research automation written in 2020.

## Engineering highlights

- Calendar-aware request partitions with leap-year support.
- JSON configuration and a dry-run-first command-line interface.
- Bounded concurrent downloads, exponential retry delays and job logging.
- Deterministic output paths based on request identity.
- NetCDF readability, requested-variable and exact hourly-coverage checks.
- Atomic publication of validated files and restart by skipping completed partitions.
- Offline tests using synthetic NetCDF data and injected download clients.

This is the acquisition stage of an ETL workflow, not a complete transformation or warehouse-loading platform.

```mermaid
flowchart TD
 A[JSON configuration] --> B[Calendar partition planner]
 B --> C[Bounded download workers]
 C --> D[CDS API or injected client]
 D --> E[Temporary NetCDF]
 E --> F{Structural validation}
 F -->|Pass| G[Atomic publish]
 F -->|Fail| H[Retry or report failure]
 G --> I[Validated output directory]
```

## Quick start

Python 3.10 or later:

```bash
python -m pip install -e ".[test]"
climate-ingest examples/config.json
python -m pytest
```

The default command prints a plan without network requests. Real acquisition requires configured CDS credentials, accepted dataset terms, compatible API access and sufficient disk space:

```bash
climate-ingest examples/config.json --execute
```

Review the request fields and quotas against the [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/) before running. Keep credentials outside source control. Do not run multiple independent processes into the same output directory.

## Repository layout

| Path | Purpose |
| --- | --- |
| [src/climate_ingestion/](src/climate_ingestion/) | Modern planner, validator, runner and CLI |
| [examples/config.json](examples/config.json) | Small leap-year example |
| [tests/](tests/) | Offline regression tests |
| [Auto-download_ERA5/](Auto-download_ERA5/) | Original research implementation, preserved unchanged |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Design and failure behavior |
| [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) | Input and permission considerations |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Performance evaluation protocol |

## Status and limitations

The original Bash scripts rewrite templates in place; they are retained for historical reference, not recommended for execution. The modern pipeline downloads hourly NetCDF partitions and validates structure. It does not certify scientific quality, validate every spatial coordinate, provide byte-level download resumption, or coordinate multiple processes. Network/API compatibility and real-data retrieval require live verification. No throughput improvement is claimed.

The related [Download_ERA5_dataset](https://github.com/3pwei/Download_ERA5_dataset) repository contains overlapping historical scripts; its visibility and contents remain unchanged.

## Author

Wade Huang — Linux automation, scientific data processing and data engineering. [Professional portfolio](https://milespapa.com/).
