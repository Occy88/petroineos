from pathlib import Path

from deltalake import DeltaTable

import petroineos.pipeline as pipeline


class FileResponse:
    def __init__(self, path: Path):
        self.path = path

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size: int):
        with self.path.open("rb") as source:
            while chunk := source.read(chunk_size):
                yield chunk


class TestPipelineIntegration:
    def test_pipeline_upserts_newer_source_version(self, monkeypatch, tmp_path):
        repo_root = Path(__file__).parents[1]
        old_file = (
            repo_root / "data/source/energy_trends_quarterly_kt_20240925T105645Z.xlsx"
        )
        latest_file = (
            repo_root / "data/source/energy_trends_quarterly_kt_20260401T100547Z.xlsx"
        )

        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(
            pipeline.requests,
            "get",
            lambda url, **kwargs: FileResponse(latest_file),
        )

        old_df = pipeline.augment(
            pipeline.sanitise(pipeline.parse_file_to_df(str(old_file)))
        )
        first_metrics = pipeline.upsert_dataframe_to_table(old_df)
        latest_metrics = pipeline.run_pipeline()
        rerun_metrics = pipeline.run_pipeline()

        table = DeltaTable("db/quarterly_kt_energy_trends").to_pandas()

        assert first_metrics["num_target_rows_inserted"] == 1938
        assert latest_metrics["num_target_rows_inserted"] == 114
        assert latest_metrics["num_target_rows_updated"] == 1938
        assert len(table) == 2052
        assert set(table["version"]) == {"20260401T100547Z"}
        assert set(table["source_file"]) == {
            "data/source/energy_trends_quarterly_kt_20260401T100547Z.xlsx"
        }
        assert rerun_metrics is None
