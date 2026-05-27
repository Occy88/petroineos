"""Command line interface for the Petroineos pipeline."""

import argparse
import logging
import pprint
from pathlib import Path
from typing import Optional, Sequence

from petroineos.pipeline import DEFAULT_OUTPUT_FILE, DEFAULT_TABLE_URI, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="petroineos",
        description="Load, clean, validate, and persist quarterly UK energy trends data.",
    )
    parser.add_argument(
        "-i",
        "--input-file",
        type=Path,
        default=None,
        help="Source Excel workbook. If omitted, the latest workbook is downloaded.",
    )
    parser.add_argument(
        "-o",
        "--output-file",
        type=Path,
        default=DEFAULT_OUTPUT_FILE,
        help=f"Final cleaned CSV path. Defaults to {DEFAULT_OUTPUT_FILE}.",
    )
    parser.add_argument(
        "--table-uri",
        type=Path,
        default=DEFAULT_TABLE_URI,
        help=f"Delta/parquet table path. Defaults to {DEFAULT_TABLE_URI}.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging verbosity. Defaults to INFO.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(message)s",
    )

    metrics = run_pipeline(
        input_file=args.input_file,
        output_file=args.output_file,
        table_uri=args.table_uri,
    )

    if metrics is None:
        logging.info("Pipeline finished without changes.")
    else:
        logging.info("Pipeline finished with metrics: %s \n", pprint.pformat(metrics))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
