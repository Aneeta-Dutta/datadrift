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
