"""Functional Requirements:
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
from functools import reduce
from typing import Optional

import requests
import pandas as pd
import pandera.pandas as pa


def download_new_file() -> Optional[str]:
    """Returns path of new file if added."""
    url = "https://assets.publishing.service.gov.uk/media/69ccf8a2eafd66b876458b52/ET_3.1_MAR_26.xlsx"
    r = requests.get(url)
    r.raise_for_status()
    file_name = "latest_file.xlsx"
    # should be tmp file
    with open(file_name, "wb") as f:
        for chunk in r.iter_content(8192):
            f.write(chunk)
    return file_name
    # create idempotency key as mentioned in table.md <version> from file if possible?
    # save to that file with that key, an older version is available under data to validate that the idempotency
    # function works?


def parse_file_to_df(file_name) -> pd.DataFrame:
    """Loads table as a dataframe from raw file"""
    df = pd.read_excel(file_name, sheet_name="Quarter")
    df = df.iloc[3:].reset_index(drop=True)
    df.to_csv("parsed.csv", index=False)
    return df


from typing import NamedTuple




def sanitise(df: pd.DataFrame) -> pd.DataFrame:
    """Sanitise raw parsed Quarter data into clean internal long format.

    Output:
      - source_metric_name: original source label
      - metric_name: internal sanitised name
      - metric_code: compound internal code
      - year
      - quarter
      - value
    """
    class MetricDefinition(NamedTuple):
        source_metric_name: str
        metric_name: str
        metric_code: str

    metrics = [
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

    def parse_quarter(value: object) -> tuple[int, int]:
        text = str(value).replace("\n", " ").strip()

        match = re.search(
            r"(?P<year>\d{4})\s+(?P<quarter>[1-4])(?:st|nd|rd|th)?\s+quarter",
            text,
            re.I,
        )

        if not match:
            raise ValueError(f"Invalid quarter header: {value!r}")

        return int(match.group("year")), int(match.group("quarter"))

    if str(df.iloc[0, 0]).strip() != "Column1":
        raise ValueError("Expected first parsed cell to be 'Column1'.")

    expected_source_metric_names = [metric.source_metric_name for metric in metrics]

    actual_source_metric_names = (
        df.iloc[1 : 1 + len(metrics), 0].astype(str).str.strip().tolist()
    )

    if actual_source_metric_names != expected_source_metric_names:
        raise ValueError(
            "Metric rows do not match expected source layout.\n"
            f"Expected: {expected_source_metric_names}\n"
            f"Actual:   {actual_source_metric_names}"
        )

    quarter_columns = df.iloc[0, 1:].tolist()

    wide = df.iloc[1 : 1 + len(metrics)].copy()
    wide.columns = ["source_metric_name", *quarter_columns]

    wide["source_metric_name"] = [metric.source_metric_name for metric in metrics]
    wide["metric_name"] = [metric.metric_name for metric in metrics]
    wide["metric_code"] = [metric.metric_code for metric in metrics]

    clean_df = wide.melt(
        id_vars=["source_metric_name", "metric_name", "metric_code"],
        var_name="quarter_label",
        value_name="value",
    )

    parsed_quarters = clean_df["quarter_label"].map(parse_quarter)

    clean_df["year"] = parsed_quarters.map(lambda item: item[0])
    clean_df["quarter"] = parsed_quarters.map(lambda item: item[1])
    clean_df["value"] = pd.to_numeric(clean_df["value"], errors="coerce")

    clean_df = clean_df[
        [
            "source_metric_name",
            "metric_name",
            "metric_code",
            "year",
            "quarter",
            "value",
        ]
    ]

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
        ],
        strict=True,
        coerce=True,
    )

    schema.validate(clean_df, lazy=True)
    clean_df.to_csv('cleaned.csv')
    return clean_df


def augment(
    df: pd.DataFrame,
    source_file: str = "latest_file.xlsx",
) -> pd.DataFrame:
    """Add final quarterly_kt_energy_trends table fields."""

    timestamp = pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    period = pd.PeriodIndex.from_fields(
        year=df["year"].astype(int),
        quarter=df["quarter"].astype(int),
        freq="Q",
    )

    out = df.copy()

    out["start_date"] = period.start_time.strftime("%Y-%m-%d")
    out["end_date"] = period.end_time.strftime("%Y-%m-%d")
    out["country"] = "gb"
    out["updated_at"] = timestamp
    out["version"] = ""
    out["source_file"] = source_file

    out["id"] = (
        out["year"].astype(str)
        + "-Q"
        + out["quarter"].astype(str)
        + "-"
        + out["metric_code"]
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
            "updated_at": pa.Column(
                str,
                pa.Check.str_matches(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"),
                nullable=False,
            ),
            "version": pa.Column(str, nullable=True),
            "source_file": pa.Column(str, nullable=False),
            "id": pa.Column(str, nullable=False, unique=True),
        },
        strict=True,
        coerce=True,
    )

    out = out[
        [
            "source_metric_name",
            "metric_name",
            "metric_code",
            "value",
            "year",
            "quarter",
            "start_date",
            "end_date",
            "country",
            "updated_at",
            "version",
            "source_file",
            "id",
        ]
    ]

    out = schema.validate(out, lazy=True)
    out.to_csv("augmented.csv")

    return out


def upsert_dataframe_to_table(df: pd.DataFrame):
    """Upserts data into table"""
    ...


def run_pipeline():
    new_file = download_new_file()
    if not new_file:
        logging.info("No new file found.")
        return
    pipeline = [
        parse_file_to_df,
        sanitise,
        augment,
        # dump_to_db,
    ]
    reduce(lambda v, f: f(v), pipeline, new_file)


def test_load():
    # download_latest_file()
    ...


def test_load_dataframe():
    run_pipeline()
    assert False
