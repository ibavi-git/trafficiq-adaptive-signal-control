import csv

from evaluation.run_benchmark import _CSV_FIELDS, run_benchmark


def test_short_benchmark_runs_both_controllers_and_writes_expected_columns(tmp_path):
    result = run_benchmark(
        output_dir=tmp_path,
        duration_seconds=60,
        tuning_seeds=(),
        evaluation_seeds=(100,),
        regimes=("balanced_low",),
    )

    with result.csv_file.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        rows = list(reader)

    assert tuple(reader.fieldnames) == _CSV_FIELDS
    assert {row["controller"] for row in rows} == {"fixed", "adaptive"}
    assert {row["seed"] for row in rows} == {"100"}
    assert len(rows) == 2
    assert result.plot_file.is_file()
    assert result.markdown_file.is_file()
