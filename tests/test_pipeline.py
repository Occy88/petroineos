from pathlib import Path

import pandas as pd

import petroineos.pipeline as pipeline


SAMPLE_FILE = (
    Path(__file__).parents[1]
    / "data/source/energy_trends_quarterly_kt_20260401T100547Z.xlsx"
)


class TestParseFileToDf:
    def test_loads_quarter_sheet_with_source_metadata(self):
        parsed = pipeline.parse_file_to_df(SAMPLE_FILE)

        assert parsed.iloc[0, 0] == "Column1"
        assert parsed.attrs == {
            "source_file": str(SAMPLE_FILE),
            "version": "20260401T100547Z",
        }


class TestSanitise:
    def test_returns_expected_clean_shape_and_keys(self):
        clean = pipeline.sanitise(pipeline.parse_file_to_df(SAMPLE_FILE))

        assert len(clean) == 2052
        assert clean[["year", "quarter", "metric_code"]].iloc[0].to_dict() == {
            "year": 1999,
            "quarter": 1,
            "metric_code": "gb.indigenous_production.total",
        }


class TestAugment:
    def test_adds_final_output_fields(self):
        clean = pipeline.sanitise(pipeline.parse_file_to_df(SAMPLE_FILE))

        augmented = pipeline.augment(clean, processed_at="2026-05-28 12:13:14")

        assert augmented.iloc[0].to_dict() == {
            "source_metric_name": "Indigenous production [note 2]",
            "metric_name": "indigenous_production",
            "metric_code": "gb.indigenous_production.total",
            "value": 34382.56,
            "year": 1999,
            "quarter": 1,
            "start_date": "1999-01-01",
            "end_date": "1999-03-31",
            "country": "gb",
            "created_at": "2026-05-28 12:13:14",
            "updated_at": "2026-05-28 12:13:14",
            "version": "20260401T100547Z",
            "source_file": str(SAMPLE_FILE),
            "id": "1999-Q1-gb.indigenous_production.total",
        }


class TestWriteOutputCsv:
    def test_writes_blank_missing_values(self, tmp_path):
        output_file = tmp_path / "output.csv"

        pipeline.write_output_csv(
            pd.DataFrame({"metric_code": ["gb.total_supply"], "value": [None]}),
            output_file,
        )

        assert output_file.read_text() == "metric_code,value\ngb.total_supply,\n"
