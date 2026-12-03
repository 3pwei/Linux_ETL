from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from climate_ingestion.pipeline import Config, execute, plan, run, validate


def config(tmp_path, **kwargs):
    return Config(date(2020, 2, 28), date(2020, 3, 2), tmp_path,
                  retry_seconds=0, **kwargs)


def fake_download(dataset, request, target):
    times = [np.datetime64(f"{request['year']}-{request['month']}-{day}T{hour}")
             for day in request["day"] for hour in request["time"]]
    data = xr.Dataset({v: ("time", np.ones(len(times))) for v in request["variable"]},
                      coords={"time": times})
    # Serialize all NetCDF library access, including writes in this fake.
    from climate_ingestion.pipeline import NETCDF_LOCK
    with NETCDF_LOCK:
        data.to_netcdf(target)


def test_leap_year_and_partition(tmp_path):
    jobs = plan(config(tmp_path))
    assert [(j.start.day, j.end.day) for j in jobs] == [(28, 29), (1, 2)]
    assert jobs[0].request()["day"] == ["28", "29"]
    assert len(jobs[0].request()["time"]) == 24


def test_full_month_and_century(tmp_path):
    jobs = plan(Config(date(2100, 2, 1), date(2100, 2, 28), tmp_path))
    assert [j.end.day for j in jobs] == [10, 20, 28]
    assert sum((j.end-j.start).days+1 for j in jobs) == 28


def test_retries_and_validated_skip(tmp_path):
    cfg = config(tmp_path)
    job = plan(cfg)[0]
    calls = []
    def flaky(dataset, request, target):
        calls.append(target)
        if len(calls) == 1:
            target.write_text("broken")
            raise OSError("simulated failure")
        fake_download(dataset, request, target)
    assert execute(job, cfg, flaky) == "downloaded"
    assert len(calls) == 2
    assert execute(job, cfg, flaky) == "skipped"
    assert len(calls) == 2
    assert not list(job.destination(tmp_path).parent.glob(".*.nc"))


def test_invalid_file_replaced(tmp_path):
    cfg = config(tmp_path)
    job = plan(cfg)[0]
    dest = job.destination(tmp_path)
    dest.parent.mkdir(parents=True)
    dest.write_text("not NetCDF")
    assert execute(job, cfg, fake_download) == "downloaded"
    validate(dest, job)


def test_failed_output_not_published(tmp_path):
    cfg = config(tmp_path, attempts=2)
    job = plan(cfg)[0]
    def broken(dataset, request, target):
        target.write_text("invalid")
    with pytest.raises(RuntimeError):
        execute(job, cfg, broken)
    assert not job.destination(tmp_path).exists()
    assert not list(job.destination(tmp_path).parent.glob(".*.nc"))


def test_parallel_and_resume(tmp_path):
    cfg = config(tmp_path, workers=2)
    assert run(cfg, fake_download) == {"downloaded": 2, "skipped": 0}
    assert run(cfg, fake_download) == {"downloaded": 0, "skipped": 2}


def test_configuration_and_identity(tmp_path):
    with pytest.raises(ValueError):
        config(tmp_path, workers=0)
    a = plan(config(tmp_path))[0]
    b = plan(config(tmp_path, variables=("other",)))[0]
    assert a.destination(tmp_path) != b.destination(tmp_path)


def test_wrong_time_coverage(tmp_path):
    job = plan(config(tmp_path))[0]
    target = tmp_path / "bad.nc"
    xr.Dataset({v: ("time", [1.]) for v in job.variables},
               coords={"time": [np.datetime64("2020-02-28")]}).to_netcdf(target)
    with pytest.raises(ValueError, match="coverage"):
        validate(target, job)
