import json

from datadrift.baseline import compare
from datadrift.config import Thresholds
from datadrift.models import ScanReport
from datadrift.reports.json_report import to_json

CFG = Thresholds()


def test_scan_report_json_shape(baseline_profile):
    report = ScanReport(source=baseline_profile.source,
                        profile=baseline_profile, findings=[])
    payload = json.loads(to_json(report))
    assert payload["datadrift_version"]
    assert payload["checked_at"]
    assert payload["overall_status"] == "ok"
    assert payload["summary"] == {"ok": 0, "warning": 0, "critical": 0}
    assert payload["findings"] == []
    assert payload["profile"]["row_count"] == 20
    schema = payload["profile"]["schema"]
    assert schema[0] == {"position": 0, "name": "order_id", "logical_type": "integer"}
    order_total = payload["profile"]["columns"]["order_total"]
    for key in ("min", "max", "mean", "median", "q1", "q3", "iqr",
                "lower_fence", "upper_fence", "outlier_count", "outlier_rate"):
        assert key in order_total


def test_drift_report_json_shape(baseline_profile, drifted_profile):
    report = compare(baseline_profile, drifted_profile, CFG,
                     baseline_path=".datadrift/baseline.json",
                     baseline_created_at="2026-07-01T00:00:00+00:00")
    payload = json.loads(to_json(report))
    assert payload["overall_status"] == "critical"
    assert payload["baseline_path"] == ".datadrift/baseline.json"
    assert payload["baseline_created_at"] == "2026-07-01T00:00:00+00:00"
    assert payload["summary"]["critical"] >= 1
    finding = payload["findings"][0]
    assert set(finding) == {"check", "severity", "column", "message", "details"}
    assert "current_profile" in payload


def test_inf_values_produce_valid_strict_json():
    import pandas as pd
    from datadrift.profiler import profile as profile_df
    prof = profile_df(pd.DataFrame({"x": [1.0, 2.0, float("inf")]}),
                      {"type": "csv", "path": "inf.csv"})
    report = ScanReport(source=prof.source, profile=prof, findings=[])
    text = to_json(report)
    assert "Infinity" not in text and "NaN" not in text
    json.loads(text)  # strict-parseable
