from pathlib import Path

import petroineos.cli as cli


class TestBuildParser:
    def test_parses_pipeline_paths_and_log_level(self):
        args = cli.build_parser().parse_args(
            [
                "--input-file",
                "source.xlsx",
                "--output-file",
                "out.csv",
                "--table-uri",
                "db/table",
                "--log-level",
                "DEBUG",
            ]
        )

        assert args.input_file == Path("source.xlsx")
        assert args.output_file == Path("out.csv")
        assert args.table_uri == Path("db/table")
        assert args.log_level == "DEBUG"


class TestMain:
    def test_runs_pipeline_with_parsed_arguments(self, monkeypatch):
        calls = {}

        def run_pipeline(input_file, output_file, table_uri):
            calls["input_file"] = input_file
            calls["output_file"] = output_file
            calls["table_uri"] = table_uri
            return {"num_target_rows_inserted": 1}

        monkeypatch.setattr(cli, "run_pipeline", run_pipeline)

        exit_code = cli.main(
            [
                "--input-file",
                "source.xlsx",
                "--output-file",
                "out.csv",
                "--table-uri",
                "db/table",
            ]
        )

        assert exit_code == 0
        assert calls == {
            "input_file": Path("source.xlsx"),
            "output_file": Path("out.csv"),
            "table_uri": Path("db/table"),
        }
