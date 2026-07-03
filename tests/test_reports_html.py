from datadrift.baseline import compare
from datadrift.config import Thresholds
from datadrift.models import ScanReport
from datadrift.reports.html_report import render_html

CFG = Thresholds()


def test_scan_html_renders(baseline_profile):
    report = ScanReport(source=baseline_profile.source,
                        profile=baseline_profile, findings=[])
    html = render_html(report)
    assert "<!DOCTYPE html>" in html
    assert "Status: OK" in html
    assert "order_total" in html
    assert "No findings" in html


def test_drift_html_renders_findings(baseline_profile, drifted_profile):
    report = compare(baseline_profile, drifted_profile, CFG,
                     baseline_path=".datadrift/baseline.json")
    html = render_html(report)
    assert "Status: CRITICAL" in html
    assert "customer_email" in html  # removed column named in findings
    assert "null_rate_drift" in html
    assert "critical" in html
    assert ".datadrift/baseline.json" in html


def test_html_renders_with_partially_missing_numeric_stats():
    # inf values are stored as None (min/max) while median stays finite;
    # the template must guard every field, not just median.
    import pandas as pd
    from datadrift.profiler import profile as profile_df
    prof = profile_df(pd.DataFrame({"x": [1.0, 2.0, float("inf")]}),
                      {"type": "csv", "path": "inf.csv"})
    report = ScanReport(source=prof.source, profile=prof, findings=[])
    html = render_html(report)
    assert "Status: OK" in html
