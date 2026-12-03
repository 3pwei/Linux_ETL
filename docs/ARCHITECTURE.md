# Architecture

The planner divides an inclusive date interval into calendar partitions ending on day 10, day 20 or the end of the month, preserving partial months and leap days. Requests contain hourly timestamps and configurable variable names. A hash of dataset and canonical request JSON identifies each output.

A bounded thread pool performs acquisition with one CDS client per attempt. NetCDF library access is serialized within the process because common backends are not thread-safe. Each attempt writes to a unique temporary file in the destination directory, validates it, and uses os.replace to publish atomically. Failed attempts clean up their temporary file and use exponential delay; existing valid outputs are skipped.

Validation checks decoded hourly timestamps, variable presence and readable payloads. It loads requested data into memory, so worker count and partition size should be chosen conservatively. It is not an integrity checksum or scientific validation. No distributed locking is provided. A hard process termination may leave temporary files; inspect and remove those only when no jobs are running.

The CLI defaults to planning. Credentials are provided through the standard CDS client configuration and are never part of the job JSON. Historical scripts remain at their original paths.
