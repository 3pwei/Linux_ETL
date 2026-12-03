"""Plan and execute date-partitioned ERA5-Land requests.

The downloader is injected so tests never contact the external CDS service.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import logging
import os
import tempfile
import time
from threading import RLock
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import numpy as np
import xarray as xr

LOGGER = logging.getLogger(__name__)
NETCDF_LOCK = RLock()
DATASET = "reanalysis-era5-land"
VARIABLES = ("volumetric_soil_water_layer_1", "volumetric_soil_water_layer_2")
HOURS = tuple(f"{hour:02d}:00" for hour in range(24))
Downloader = Callable[[str, dict, Path], None]


@dataclass(frozen=True)
class Config:
    """Immutable job settings; output paths are relative to the caller."""

    start: date
    end: date
    output: Path
    workers: int = 2
    attempts: int = 3
    retry_seconds: float = 2.0
    variables: tuple[str, ...] = VARIABLES

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError("Start date must precede or equal end date.")
        if not 1 <= self.workers <= 8 or not 1 <= self.attempts <= 10:
            raise ValueError("Workers must be 1–8 and attempts 1–10.")
        if not np.isfinite(self.retry_seconds) or self.retry_seconds < 0:
            raise ValueError("Retry delay must be finite and nonnegative.")
        if not self.variables or not all(isinstance(v, str) and v.strip() for v in self.variables):
            raise ValueError("At least one valid variable is required.")
        if len(set(self.variables)) != len(self.variables):
            raise ValueError("Duplicate variables are not allowed.")

    @classmethod
    def from_json(cls, path: Path) -> Config:
        """Load explicit JSON configuration without reading credentials."""
        data = json.loads(path.read_text(encoding="utf-8"))
        data["start"] = date.fromisoformat(data["start"])
        data["end"] = date.fromisoformat(data["end"])
        data["output"] = Path(data["output"])
        if "variables" in data:
            if not isinstance(data["variables"], list):
                raise ValueError("Variables must be a JSON array.")
            data["variables"] = tuple(data["variables"])
        return cls(**data)


@dataclass(frozen=True)
class Job:
    """One calendar partition and its deterministic output identity."""

    start: date
    end: date
    variables: tuple[str, ...]

    def request(self) -> dict:
        """Create a CDS request with padded dates and all hourly steps."""
        return {
            "variable": list(self.variables),
            "year": self.start.strftime("%Y"),
            "month": self.start.strftime("%m"),
            "day": [f"{d:02d}" for d in range(self.start.day, self.end.day + 1)],
            "time": list(HOURS),
            "data_format": "netcdf",
            "download_format": "unarchived",
        }

    def destination(self, output: Path) -> Path:
        """Include a request fingerprint to avoid variable-set collisions."""
        payload = json.dumps([DATASET, self.request()], sort_keys=True).encode()
        key = hashlib.sha256(payload).hexdigest()[:16]
        return output / str(self.start.year) / f"{self.start:%Y%m%d}-{self.end:%Y%m%d}-{key}.nc"


def plan(config: Config) -> list[Job]:
    """Split the inclusive date range at days 10, 20 and month end."""
    jobs = []
    current = config.start
    while current <= config.end:
        last = calendar.monthrange(current.year, current.month)[1]
        boundary = min(day for day in (10, 20, last) if day >= current.day)
        end = min(config.end, current.replace(day=boundary))
        jobs.append(Job(current, end, config.variables))
        if end == config.end:
            break
        current = end + timedelta(days=1)
    return jobs


def validate(path: Path, job: Job) -> None:
    """Check readable NetCDF, expected variables and exact hourly coverage.

    ERA5-Land soil water fields may use the CDS short names swvl1/swvl2.
    This is structural validation, not scientific quality certification.
    """
    aliases = {
        "volumetric_soil_water_layer_1": "swvl1",
        "volumetric_soil_water_layer_2": "swvl2",
    }
    with NETCDF_LOCK, xr.open_dataset(path) as data:
        time_name = next((name for name in ("valid_time", "time") if name in data.coords), None)
        if time_name is None or data[time_name].ndim != 1:
            raise ValueError("Missing one-dimensional time coordinate.")
        actual = data[time_name].values
        expected = np.arange(np.datetime64(job.start, "h"),
                             np.datetime64(job.end + timedelta(days=1), "h"),
                             np.timedelta64(1, "h"))
        if not np.issubdtype(actual.dtype, np.datetime64) or not np.array_equal(np.sort(actual), expected):
            raise ValueError("NetCDF hourly coverage does not match request.")
        time_dim = data[time_name].dims[0]
        for variable in job.variables:
            key = variable if variable in data.data_vars else aliases.get(variable, variable)
            if key not in data.data_vars or time_dim not in data[key].dims or not data[key].size:
                raise ValueError(f"Missing or empty requested variable: {variable}")
            # Read the payload as well as metadata to catch truncated files.
            data[key].load()


def cds_download(dataset: str, request: dict, target: Path) -> None:
    """Create a separate CDS client per attempt using external credentials."""
    import cdsapi

    cdsapi.Client().retrieve(dataset, request, str(target))


def execute(job: Job, config: Config, download: Downloader = cds_download) -> str:
    """Skip valid outputs, retry failures, and publish validated files atomically.

    Partial files are removed after failed attempts. The caller must avoid
    simultaneous independent pipeline processes targeting the same directory.
    """
    destination = job.destination(config.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            validate(destination, job)
        except Exception:
            LOGGER.warning("Existing output failed validation: %s", destination.name)
        else:
            LOGGER.info("Skipped validated output: %s", destination.name)
            return "skipped"
    for attempt in range(1, config.attempts + 1):
        fd, name = tempfile.mkstemp(prefix=f".{destination.stem}-", suffix=".nc",
                                    dir=destination.parent)
        os.close(fd)
        temporary = Path(name)
        try:
            download(DATASET, job.request(), temporary)
            validate(temporary, job)
            os.replace(temporary, destination)
            LOGGER.info("Published validated output: %s", destination.name)
            return "downloaded"
        except Exception as error:
            # Avoid emitting request URLs or credentials from provider exceptions.
            LOGGER.warning("Attempt %d/%d failed for %s (%s)", attempt,
                           config.attempts, destination.name, type(error).__name__)
            if attempt == config.attempts:
                raise RuntimeError(f"Job exhausted retries: {destination.name}") from None
            time.sleep(config.retry_seconds * 2 ** (attempt - 1))
        finally:
            temporary.unlink(missing_ok=True)
    raise AssertionError("Unreachable retry state")


def run(config: Config, download: Downloader = cds_download) -> dict[str, int]:
    """Execute independent partitions with bounded concurrency and report counts."""
    jobs = plan(config)
    # Downloads run concurrently; the validator serializes NetCDF access.
    with ThreadPoolExecutor(max_workers=config.workers) as pool:
        statuses = list(pool.map(lambda job: execute(job, config, download), jobs))
    return {status: statuses.count(status) for status in ("downloaded", "skipped")}
