import pandas as pd

from datadrift.checks.schema import check_schema_drift
from datadrift.config import Thresholds
from datadrift.models import LogicalType, Severity
from datadrift.profiler import profile
from datadrift.type_inference import detect_date_format

from conftest import make_column, make_profile

CFG = Thresholds()
META = {"type": "csv", "path": "test.csv"}


def test_detect_iso_format():
    series = pd.Series(["2024-01-05", "2024-02-01", "2024-12-31"])
    assert detect_date_format(series) == "%Y-%m-%d"


def test_detect_us_format():
    series = pd.Series(["01/05/2024", "02/01/2024", "12/31/2024"])
    assert detect_date_format(series) == "%m/%d/%Y"


def test_ambiguous_day_month_resolves_consistently():
    # 01/02/2024 parses as both %m/%d and %d/%m; candidate order must win
    # the same way on every run so baseline vs current never false-alarms.
    series = pd.Series(["01/02/2024", "03/04/2024"])
    assert detect_date_format(series) == "%m/%d/%Y"


def test_unrecognized_format_returns_none():
    assert detect_date_format(pd.Series(["Week 12 of 2024", "Week 13 of 2024"])) is None


def test_profiler_stores_date_format(baseline_profile):
    assert baseline_profile.column("signup_date").date_format == "%Y-%m-%d"
    assert baseline_profile.column("customer_email").date_format is None


def test_date_format_change_flagged_critical():
    base = make_profile([make_column(name="d", logical_type=LogicalType.DATE,
                                     date_format="%Y-%m-%d")])
    cur = make_profile([make_column(name="d", logical_type=LogicalType.DATE,
                                    date_format="%d/%m/%Y")])
    findings = check_schema_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["schema_drift.date_format_changed"]
    assert findings[0].severity == Severity.CRITICAL


def test_date_format_change_end_to_end():
    # The sneaky case: every current value still parses as a date, just in a
    # different format. (Unparseable format changes surface as type_changed.)
    base_df = pd.DataFrame({"d": ["2024-01-05", "2024-02-01", "2024-03-15"]})
    cur_df = pd.DataFrame({"d": ["05/01/2024", "01/02/2024", "03/03/2024"]})
    base, cur = profile(base_df, META), profile(cur_df, META)
    checks = [f.check for f in check_schema_drift(base, cur, CFG)]
    assert "schema_drift.date_format_changed" in checks


def test_unknown_format_on_either_side_is_not_compared():
    base = make_profile([make_column(name="d", logical_type=LogicalType.DATE,
                                     date_format="%Y-%m-%d")])
    cur = make_profile([make_column(name="d", logical_type=LogicalType.DATE,
                                    date_format=None)])
    assert check_schema_drift(base, cur, CFG) == []


def test_same_format_no_finding(baseline_profile):
    assert check_schema_drift(baseline_profile, baseline_profile, CFG) == []
