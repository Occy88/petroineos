# Petroineos Energy Trends Pipeline

This package loads the UK government Energy Trends workbook for "Supply and use of crude oil, natural gas liquids, and feedstocks", cleans the `Quarter` tab, validates the result, writes the final CSV, and upserts the same data into a local Delta/parquet table.

## Installation

```bash
poetry install
```

## Use

Run with an explicit workbook and output CSV:

```bash
poetry run petroineos \
  --input-file data/source/energy_trends_quarterly_kt_20260401T100547Z.xlsx \
  --output-file augmented.csv
```

If `--input-file` is omitted, the pipeline downloads the configured latest source workbook, archives it under `data/source/`, and skips processing when the downloaded workbook is not newer than the archived files.

The main CLI options are:

```bash
poetry run petroineos --help
```

- `--input-file`: source Excel workbook. Optional; defaults to downloading the latest workbook.
- `--output-file`: final cleaned CSV path. Defaults to `augmented.csv`.
- `--table-uri`: local Delta/parquet table path. Defaults to `db/quarterly_kt_energy_trends`.
- `--log-level`: logging verbosity. Defaults to `INFO`.

## What Happens

The pipeline reads the `Quarter` worksheet, removes the source header noise, validates the expected metric layout, and reshapes the workbook from wide quarter columns into a long time-series table.

The final CSV contains one row per metric and quarter with:

- original source metric name
- standardised metric name and metric code
- value in quarterly kilotonnes
- year, quarter, start date, and end date
- country code
- processing timestamps
- workbook version and source filename
- deterministic business id

Missing values are written as blank CSV fields. Dates use `yyyy-MM-dd`; timestamps use `yyyy-MM-dd HH:mm:ss`.

## Storage

The local database is a Delta table at `db/quarterly_kt_energy_trends`. Delta stores the table as parquet files plus a transaction log in `_delta_log`, so the data can be read efficiently while still supporting idempotent upserts.

Rows are keyed by `id`, built from `year`, `quarter`, and `metric_code`. New rows are inserted, and existing rows are updated only when the incoming workbook version is newer. The table is partitioned by `year` to keep time-range reads efficient.

The table design rationale is documented in `table.md`.

## Tests

```bash
poetry run pytest
```
