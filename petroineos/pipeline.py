"""Pipeline for the Petroineos data engineering challenge.


Functional Requirements:
- Design a Delta or Iceberg table schema in table.md, including business usage assumptions, expected read/query patterns, write patterns, concurrency handling, deduplication/upsert approach, and an optimized table structure.
- Build a data pipeline that loads the "Quarter" tab from the "Supply and use of crude oil, natural gas liquids, and feedstocks" Excel dataset.
- Clean the loaded data into a consistent, well-structured DataFrame matching the schema defined in table.md.
- Leave missing values blank.
- Standardize dates as yyyy-MM-dd and timestamps as yyyy-MM-dd HH:mm:ss.
- Retain the processing timestamp and original input filename in the output.
- Optionally download the latest source file from the UK government website.
- Validate the loaded file with checks for row-count threshold, missing-value threshold, and required key columns.
- Save the cleaned DataFrame as a CSV following the Part A schema, and include an example cleaned CSV in the submission.
- Allow input and output file locations to be provided as package parameters with sensible defaults.
- Provide production-support logging for diagnosing pipeline issues.
- Include source code, README run instructions, and a compilable/packageable solution submission.

"""

import logging
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, NamedTuple, Optional, Union

import pandas as pd
import pandera.pandas as pa
import pyarrow as arrow
import requests
from deltalake import DeltaTable, write_deltalake
from deltalake.exceptions import TableNotFoundError
from openpyxl import load_workbook

PathLike = Union[str, Path]

SOURCE_URL = (
    "https://assets.publishing.service.gov.uk/media/69ccf8a2eafd66b876458b52/"
    "ET_3.1_MAR_26.xlsx"
)
DEFAULT_ARCHIVE_DIR = Path("data/source")
DEFAULT_OUTPUT_FILE = Path("augmented.csv")
DEFAULT_TABLE_URI = Path("db/quarterly_kt_energy_trends")


class MetricDefinition(NamedTuple):
    source_metric_name: str
    metric_name: str
    metric_code: str


METRICS = [
    MetricDefinition(
        "Indigenous production [note 2]",
        "indigenous_production",
        "gb.indigenous_production.total",
    ),
    MetricDefinition(
        "Crude oil",
        "crude_oil",
        "gb.indigenous_production.crude_oil",
    ),
    MetricDefinition(
        "NGLs [note 3]",
        "ngls",
        "gb.indigenous_production.ngls",
    ),
    MetricDefinition(
        "Feedstocks",
        "feedstocks",
        "gb.indigenous_production.feedstocks",
    ),
    MetricDefinition(
        "Imports [note 4]",
        "import",
        "gb.import.total",
    ),
    MetricDefinition(
        "Crude oil & NGLs",
        "crude_oil_and_ngls",
        "gb.import.crude_oil_and_ngls",
    ),
    MetricDefinition(
        "Feedstocks",
        "feedstocks",
        "gb.import.feedstocks",
    ),
    MetricDefinition(
        "Exports [note 4]",
        "export",
        "gb.export.total",
    ),
    MetricDefinition(
        "Crude Oil & NGLs",
        "crude_oil_and_ngls",
        "gb.export.crude_oil_and_ngls",
    ),
    MetricDefinition(
        "Feedstocks",
        "feedstocks",
        "gb.export.feedstocks",
    ),
    MetricDefinition(
        "Stock change [note 5]",
        "stock_change",
        "gb.stock_change",
    ),
    MetricDefinition(
        "Transfers [note 6]",
        "transfers",
        "gb.transfers",
    ),
    MetricDefinition(
        "Total supply",
        "total_supply",
        "gb.total_supply",
    ),
    MetricDefinition(
        "Statistical difference [note 7]",
        "statistical_difference",
        "gb.statistical_difference",
    ),
    MetricDefinition(
        "Total demand",
        "total_demand",
        "gb.total_demand",
    ),
    MetricDefinition(
        "Transformation",
        "transformation",
        "gb.transformation.total",
    ),
    MetricDefinition(
        "Petroleum refineries",
        "petroleum_refineries",
        "gb.transformation.petroleum_refineries",
    ),
    MetricDefinition(
        "Energy industry use",
        "energy_industry_use",
        "gb.energy_industry_use.total",
    ),
    MetricDefinition(
        "Oil & gas extraction",
        "oil_and_gas_extraction",
        "gb.energy_industry_use.oil_and_gas_extraction",
    ),
]


def source_file_version(file_name: PathLike) -> str:
    """Return an orderable version from workbook source metadata."""
    workbook = load_workbook(file_name, read_only=True, data_only=True)
    modified_at = workbook.properties.modified
    workbook.close()

    if modified_at is None:
        raise ValueError(f"Workbook has no modified timestamp: {file_name}")

    return modified_at.strftime("%Y%m%dT%H%M%SZ")


def download_new_file(
    archive_dir: PathLike = DEFAULT_ARCHIVE_DIR,
    source_url: str = SOURCE_URL,
) -> Optional[str]:
    """Download the latest workbook and return archived path if it is new."""
    archive_path = Path(archive_dir)
    archive_path.mkdir(parents=True, exist_ok=True)

    logging.info("Downloading source workbook from %s.", source_url)
    response = requests.get(source_url, timeout=60)
    response.raise_for_status()

    with tempfile.NamedTemporaryFile(suffix=".xlsx") as temp_file:
        for chunk in response.iter_content(8192):
            temp_file.write(chunk)
        temp_file.flush()

        version = source_file_version(temp_file.name)
        latest_archived_version = max(
            (
                path.stem.replace("energy_trends_quarterly_kt_", "")
                for path in archive_path.glob("energy_trends_quarterly_kt_*.xlsx")
            ),
            default=None,
        )

        if latest_archived_version and version <= latest_archived_version:
            logging.info(
                "Source version %s is not newer than archived version %s.",
                version,
                latest_archived_version,
            )
            return None

        output_path = archive_path / f"energy_trends_quarterly_kt_{version}.xlsx"
        shutil.copy2(temp_file.name, output_path)
        logging.info("Archived source workbook at %s.", output_path)
        return str(output_path)


def parse_file_to_df(file_name: PathLike) -> pd.DataFrame:
    """Load the Quarter tab from the source workbook."""
    logging.info("Reading Quarter worksheet from %s.", file_name)
    df = pd.read_excel(file_name, sheet_name="Quarter")
    df = df.iloc[3:].reset_index(drop=True)
    df.attrs["source_file"] = str(file_name)
    df.attrs["version"] = source_file_version(file_name)
    return df


def _parse_quarter(value: object) -> tuple[int, int]:
    """Parses the Quarter fields using regex.

    <year> <quarter> -> int, int
    1999 3rd quarter -> 1999, 3
    """
    text = str(value).replace("\n", " ").strip()
    match = re.search(
        r"(?P<year>\d{4})\s+(?P<quarter>[1-4])(?:st|nd|rd|th)?\s+quarter",
        text,
        re.I,
    )

    if not match:
        raise ValueError(f"Invalid quarter header: {value!r}")

    return int(match.group("year")), int(match.group("quarter"))


def sanitise(df: pd.DataFrame) -> pd.DataFrame:
    """Sanitise raw parsed Quarter data into a clean long-format DataFrame."""
    if str(df.iloc[0, 0]).strip() != "Column1":
        raise ValueError("Expected first parsed cell to be 'Column1'.")

    expected_source_metric_names = [metric.source_metric_name for metric in METRICS]
    actual_source_metric_names = (
        df.iloc[1 : 1 + len(METRICS), 0].astype(str).str.strip().tolist()
    )

    if actual_source_metric_names != expected_source_metric_names:
        raise ValueError(
            "Metric rows do not match expected source layout.\n"
            f"Expected: {expected_source_metric_names}\n"
            f"Actual:   {actual_source_metric_names}"
        )

    quarter_columns = df.iloc[0, 1:].tolist()

    wide = df.iloc[1 : 1 + len(METRICS)].copy()
    wide.columns = ["source_metric_name", *quarter_columns]
    wide["source_metric_name"] = expected_source_metric_names
    wide["metric_name"] = [metric.metric_name for metric in METRICS]
    wide["metric_code"] = [metric.metric_code for metric in METRICS]

    clean_df = wide.melt(
        id_vars=["source_metric_name", "metric_name", "metric_code"],
        var_name="quarter_label",
        value_name="value",
    )

    parsed_quarters = clean_df["quarter_label"].map(_parse_quarter)
    clean_df["year"] = parsed_quarters.map(lambda item: item[0])
    clean_df["quarter"] = parsed_quarters.map(lambda item: item[1])
    clean_df["value"] = pd.to_numeric(clean_df["value"], errors="coerce")

    schema = pa.DataFrameSchema(
        {
            "source_metric_name": pa.Column(str, nullable=False),
            "metric_name": pa.Column(str, nullable=False),
            "metric_code": pa.Column(str, nullable=False),
            "year": pa.Column(int, pa.Check.ge(1900), nullable=False),
            "quarter": pa.Column(
                int,
                pa.Check.isin([1, 2, 3, 4]),
                nullable=False,
            ),
            "value": pa.Column(float, nullable=True),
        },
        checks=[
            pa.Check(
                lambda data: len(data) >= 1000,
                error="Expected at least 1000 rows after sanitising",
            ),
            pa.Check(
                lambda data: data["metric_code"].str.startswith("gb.").all(),
                error="All metric_code values must start with 'gb.'",
            ),
            pa.Check(
                lambda data: data.isna().mean().max() < 0.05,
                error="Expected less than 5% missing values in any column",
            ),
        ],
        strict="filter",
        coerce=True,
    )

    clean_df = schema.validate(clean_df, lazy=True)
    clean_df.attrs.update(df.attrs)
    logging.info("Sanitised source workbook into %d rows.", len(clean_df))
    return clean_df


def augment(df: pd.DataFrame, processed_at: Optional[str] = None) -> pd.DataFrame:
    """Add final table fields for quarterly_kt_energy_trends."""
    source_file = df.attrs["source_file"]
    version = df.attrs["version"]
    processed_timestamp = processed_at or pd.Timestamp.utcnow().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    period = pd.PeriodIndex.from_fields(
        year=df["year"].astype(int),
        quarter=df["quarter"].astype(int),
        freq="Q",
    )

    df["start_date"] = period.start_time.strftime("%Y-%m-%d")
    df["end_date"] = period.end_time.strftime("%Y-%m-%d")
    df["country"] = "gb"
    df["version"] = version
    df["source_file"] = source_file
    df["created_at"] = processed_timestamp
    df["updated_at"] = processed_timestamp
    df["id"] = (
        df["year"].astype(str)
        + "-Q"
        + df["quarter"].astype(str)
        + "-"
        + df["metric_code"]
    )

    schema = pa.DataFrameSchema(
        {
            "source_metric_name": pa.Column(str, nullable=False),
            "metric_name": pa.Column(str, nullable=False),
            "metric_code": pa.Column(str, nullable=False),
            "value": pa.Column(float, nullable=True),
            "year": pa.Column(int, pa.Check.ge(1900), nullable=False),
            "quarter": pa.Column(
                int,
                pa.Check.isin([1, 2, 3, 4]),
                nullable=False,
            ),
            "start_date": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2}$"),
                nullable=False,
            ),
            "end_date": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2}$"),
                nullable=False,
            ),
            "country": pa.Column(str, pa.Check.str_matches(r"^[a-z]{2}$")),
            "created_at": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"),
                nullable=False,
            ),
            "updated_at": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"),
                nullable=False,
            ),
            "version": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{8}T\d{6}Z$"),
                nullable=False,
            ),
            "source_file": pa.Column(str, nullable=False),
            "id": pa.Column(str, nullable=False, unique=True),
        },
        strict=True,
        coerce=True,
    )

    return schema.validate(df, lazy=True)[list(schema.columns)]


def write_output_csv(df: pd.DataFrame, output_file: PathLike) -> Path:
    """Write the final clean CSV and leave missing values blank."""
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, na_rep="")
    logging.info("Wrote final CSV to %s.", output_path)
    return output_path


def upsert_dataframe_to_table(
    df: pd.DataFrame,
    table_uri: PathLike = DEFAULT_TABLE_URI,
) -> dict[str, Any]:
    """Upsert all rows into the Delta table using the business id key."""
    table_path = str(table_uri)

    source_table = arrow.Table.from_pandas(df, preserve_index=False)

    try:
        delta_table = DeltaTable(table_path)
    except TableNotFoundError:
        logging.info("Creating Delta table at %s with %d rows.", table_path, len(df))
        write_deltalake(
            table_path,
            source_table,
            mode="overwrite",
            partition_by=["year"],
        )
        return {
            "num_source_rows": len(df),
            "num_target_rows_inserted": len(df),
            "num_target_rows_updated": 0,
        }

    metrics = (
        delta_table.merge(
            source=source_table,
            predicate="target.id = source.id",
            source_alias="source",
            target_alias="target",
            merge_schema=True,
        )
        .when_matched_update_all(
            predicate="source.version > target.version",
            except_cols=["created_at"],
        )
        .when_not_matched_insert_all()
        .execute()
    )
    return metrics


def run_pipeline(
    input_file: Optional[PathLike] = None,
    output_file: PathLike = DEFAULT_OUTPUT_FILE,
    table_uri: PathLike = DEFAULT_TABLE_URI,
    archive_dir: PathLike = DEFAULT_ARCHIVE_DIR,
) -> Optional[dict[str, Any]]:
    """Run the pipeline and return Delta upsert metrics."""
    file_to_process = str(input_file) if input_file else download_new_file(archive_dir)
    if not file_to_process:
        logging.info("No new source file found.")
        return None

    processed_at = pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    parsed = parse_file_to_df(file_to_process)
    clean = sanitise(parsed)
    final_df = augment(clean, processed_at=processed_at)
    write_output_csv(final_df, output_file)
    return upsert_dataframe_to_table(final_df, table_uri=table_uri)
