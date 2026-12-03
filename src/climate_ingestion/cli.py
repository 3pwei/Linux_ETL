"""Command-line interface for planning and running the ingestion pipeline."""
import argparse
import json
import logging
from pathlib import Path

from .pipeline import Config, plan, run


def main() -> int:
    """Return a nonzero status for failed configuration or acquisition."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--execute", action="store_true",
                        help="Submit real CDS requests; default is a dry-run plan.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = Config.from_json(args.config)
        if args.execute:
            print(json.dumps(run(config)))
        else:
            print(json.dumps([{"request": job.request(), "output": str(job.destination(config.output))}
                              for job in plan(config)], indent=2))
        return 0
    except Exception as error:
        logging.error("Pipeline failed (%s). Check configuration and job logs.", type(error).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
