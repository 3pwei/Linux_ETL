# Automated Climate Data ETL Pipeline (Linux_ETL)

Historical Linux and Python automation for retrieving ERA5-Land climate data in batches from the Copernicus Climate Data Store (CDS).

## Overview

This project automates repetitive climate-data acquisition tasks by splitting requests into date ranges, preparing output directories and launching background download jobs. It demonstrates the data-ingestion and orchestration foundations of an ETL workflow; it does not currently implement a full downstream transformation or loading platform.

## Technical highlights

- Python CDS API integration.
- Year, month and day-range partitioning.
- Hourly soil-water variable retrieval in NetCDF format.
- Bash-based job preparation and background execution.
- Output directory organization and per-job logs.

## Current workflow

```mermaid
flowchart TD
 A[Year range and download path] --> B[Bash job preparation]
 B --> C[Date-partitioned background jobs]
 C --> D[Python CDS API requests]
 D --> E[NetCDF files]
 C --> F[Execution logs]
```

## Repository structure

| Path | Purpose |
| --- | --- |
| [Auto-download_ERA5/CDS_Download_Year.py](Auto-download_ERA5/CDS_Download_Year.py) | Climate-data request construction |
| [Auto-download_ERA5/execute.sh](Auto-download_ERA5/execute.sh) | Historical batch orchestration |
| [Auto-download_ERA5/submit/](Auto-download_ERA5/submit/) | Folder and job preparation scripts |
| [Auto-download_ERA5/clean_temp.sh](Auto-download_ERA5/clean_temp.sh) | Temporary-file cleanup helper |

## Prerequisites and safe reproduction

The original scripts require a Linux environment, Bash, Python, cdsapi, appropriate CDS credentials and access to the requested dataset.

The historical orchestrator modifies source templates in place using sed and launches background jobs. Do not run it unmodified against valuable data or a shared checkout. Review paths, dates, cleanup commands, API compatibility and request quotas first; use an isolated working directory and a small date range. Keep credentials outside version control.

See [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/) for dataset access and current API setup.

## Engineering status

Historical data-ingestion automation. Configuration externalization, idempotency, bounded concurrency, retries, file validation and structured logging are proposed improvements, not existing verified features. No current integration-test or production-readiness claim is made.

The related historical repository [Download_ERA5_dataset](https://github.com/3pwei/Download_ERA5_dataset) contains overlapping download scripts. Linux_ETL is the proposed portfolio entry point; consolidation has not yet been performed.

## Author

Wade Huang — Python automation, Linux and data engineering. [Professional portfolio](https://milespapa.com/).
