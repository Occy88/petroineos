"""Petroineos energy trends pipeline package."""

from petroineos.pipeline import (
    DEFAULT_ARCHIVE_DIR,
    DEFAULT_OUTPUT_FILE,
    DEFAULT_TABLE_URI,
    augment,
    download_new_file,
    parse_file_to_df,
    run_pipeline,
    sanitise,
    source_file_version,
    upsert_dataframe_to_table,
    write_output_csv,
)

__all__ = [
    "DEFAULT_ARCHIVE_DIR",
    "DEFAULT_OUTPUT_FILE",
    "DEFAULT_TABLE_URI",
    "augment",
    "download_new_file",
    "parse_file_to_df",
    "run_pipeline",
    "sanitise",
    "source_file_version",
    "upsert_dataframe_to_table",
    "write_output_csv",
]
