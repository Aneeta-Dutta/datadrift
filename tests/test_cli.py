import json

import pytest

from datadrift.cli import main


@pytest.fixture
def paths(tmp_path):
    return {
        "out": str(tmp_path / "report"),
        "baseline": str(tmp_path / "baseline.json"),
    }


def test_scan_clean_csv_exits_zero(baseline_csv, paths, capsys):
    code = main(["scan", str(baseline_csv), "--output-dir", paths["out"]])
    assert code == 0
    out = capsys.readouterr().out
    assert "clean" in out


def test_scan_writes_both_reports(baseline_csv, paths, tmp_path):
    main(["scan", str(baseline_csv), "--output-dir", paths["out"]])
    report_dir = tmp_path / "report"
    assert (report_dir / "report.json").exists()
    assert (report_dir / "report.html").exists()
    payload = json.loads((report_dir / "report.json").read_text())
    assert payload["overall_status"] == "ok"


def test_scan_fail_on_warning(drifted_csv, paths):
    # drifted.csv standalone has a >20% null column -> critical finding
    code = main(["scan", str(drifted_csv), "--output-dir", paths["out"],
                 "--fail-on", "warning"])
    assert code == 2


def test_baseline_then_check_detects_drift(baseline_csv, drifted_csv, paths):
    code = main(["baseline", str(baseline_csv),
                 "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]])
    assert code == 0

    code = main(["check", str(drifted_csv),
                 "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]])
    assert code == 2  # critical drift with default --fail-on critical


def test_check_self_is_clean(baseline_csv, paths):
    main(["baseline", str(baseline_csv), "--baseline-path", paths["baseline"],
          "--output-dir", paths["out"]])
    code = main(["check", str(baseline_csv), "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]])
    assert code == 0


def test_check_report_contains_injected_drifts(baseline_csv, drifted_csv, paths, tmp_path):
    main(["baseline", str(baseline_csv), "--baseline-path", paths["baseline"],
          "--output-dir", paths["out"]])
    main(["check", str(drifted_csv), "--baseline-path", paths["baseline"],
          "--output-dir", paths["out"]])
    payload = json.loads((tmp_path / "report" / "report.json").read_text())
    checks = {f["check"] for f in payload["findings"]}
    assert checks == {
        "schema_drift.column_removed",
        "schema_drift.column_added",
        "schema_drift.columns_reordered",
        "null_rate_drift",
        "duplicate_rate_drift",
        "outlier_drift",
    }
    assert (tmp_path / "report" / "report.html").exists()


def test_baseline_refuses_overwrite(baseline_csv, paths, capsys):
    main(["baseline", str(baseline_csv), "--baseline-path", paths["baseline"],
          "--output-dir", paths["out"]])
    code = main(["baseline", str(baseline_csv), "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]])
    assert code == 3
    assert "--force" in capsys.readouterr().err

    code = main(["baseline", str(baseline_csv), "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"], "--force"])
    assert code == 0


def test_check_without_baseline_errors(baseline_csv, paths, capsys):
    code = main(["check", str(baseline_csv),
                 "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]])
    assert code == 3
    assert "baseline" in capsys.readouterr().err.lower()


def test_missing_file_errors(paths, capsys):
    code = main(["scan", "no/such/file.csv", "--output-dir", paths["out"]])
    assert code == 3
    assert "not found" in capsys.readouterr().err


def test_scan_empty_csv_no_crash(empty_csv, paths):
    code = main(["scan", str(empty_csv), "--output-dir", paths["out"]])
    assert code == 0


def test_scan_sqlite_table(tmp_path, paths):
    from test_loader import _make_sqlite_db
    db = _make_sqlite_db(tmp_path)
    code = main(["scan", str(db), "--table", "orders", "--output-dir", paths["out"]])
    assert code == 0
    payload = json.loads((tmp_path / "report" / "report.json").read_text())
    assert payload["source"] == {"type": "sqlite", "path": str(db), "table": "orders"}


def test_baseline_and_check_sqlite(tmp_path, paths):
    from test_loader import _make_sqlite_db
    db = _make_sqlite_db(tmp_path)
    assert main(["baseline", str(db), "--table", "orders",
                 "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]]) == 0
    assert main(["check", str(db), "--table", "orders",
                 "--baseline-path", paths["baseline"],
                 "--output-dir", paths["out"]]) == 0


def test_config_file_thresholds_and_ignore(baseline_csv, drifted_csv, paths, tmp_path):
    config = tmp_path / "datadrift.toml"
    # Ignoring the renamed/null-spiked columns (which also undoes the reorder)
    # and relaxing the remaining thresholds silences every injected drift.
    config.write_text(
        'ignore_columns = ["customer_email", "email", "country"]\n'
        '[thresholds]\n'
        'outlier_rate_drift_threshold = 0.99\n'
        'duplicate_drift_threshold = 0.99\n'
    )
    main(["baseline", str(baseline_csv), "--config", str(config),
          "--baseline-path", paths["baseline"], "--output-dir", paths["out"]])
    code = main(["check", str(drifted_csv), "--config", str(config),
                 "--baseline-path", paths["baseline"], "--output-dir", paths["out"]])
    assert code == 0
    payload = json.loads((tmp_path / "report" / "report.json").read_text())
    assert payload["findings"] == []
    assert "country" not in payload["current_profile"]["columns"]


def test_cli_flag_beats_config_file(baseline_csv, paths, tmp_path):
    config = tmp_path / "datadrift.toml"
    config.write_text('[thresholds]\nnull_warn = 0.9\nnull_critical = 0.95\n')
    # Flag forces warn threshold to 0 -> clean file has no nulls, still clean
    code = main(["scan", str(baseline_csv), "--config", str(config),
                 "--null-warn", "0.0", "--output-dir", paths["out"]])
    assert code == 0


def test_missing_config_file_is_operational_error(baseline_csv, paths, capsys):
    code = main(["scan", str(baseline_csv), "--config", "nope.toml",
                 "--output-dir", paths["out"]])
    assert code == 3
    assert "not found" in capsys.readouterr().err


def test_bad_config_value_exits_3_not_1(baseline_csv, paths, tmp_path, capsys):
    config = tmp_path / "datadrift.toml"
    config.write_text('[thresholds]\nnull_warn = true\n')
    code = main(["scan", str(baseline_csv), "--config", str(config),
                 "--output-dir", paths["out"]])
    assert code == 3
    assert "must be a number" in capsys.readouterr().err


def test_scan_flags_duplicate_and_blank_headers(tmp_path, paths):
    path = tmp_path / "h.csv"
    path.write_text("a,a,,b\n1,2,3,4\n5,6,7,8\n")
    code = main(["scan", str(path), "--output-dir", paths["out"],
                 "--fail-on", "warning"])
    assert code == 1
    payload = json.loads((tmp_path / "report" / "report.json").read_text())
    checks = sorted(f["check"] for f in payload["findings"])
    assert checks == ["schema.duplicate_column_name", "schema.unnamed_column"]
