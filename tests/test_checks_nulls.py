import pytest

from datadrift.checks.nulls import check_null_drift, check_null_rates
from datadrift.config import Thresholds
from datadrift.models import Severity

from conftest import make_column, make_profile

CFG = Thresholds()


def _profile_with_null_rate(rate, name="col"):
    return make_profile([make_column(name=name, null_rate=rate,
                                     null_count=int(rate * 100))])


def test_clean_column_no_finding():
    assert check_null_rates(_profile_with_null_rate(0.0), CFG) == []


def test_exactly_at_warn_threshold_no_finding():
    assert check_null_rates(_profile_with_null_rate(0.05), CFG) == []


def test_just_over_warn_threshold_is_warning():
    findings = check_null_rates(_profile_with_null_rate(0.051), CFG)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert findings[0].check == "null_rate"


def test_over_critical_threshold_is_critical():
    findings = check_null_rates(_profile_with_null_rate(0.25), CFG)
    assert findings[0].severity == Severity.CRITICAL


def test_null_drift_fires_on_spike():
    base = _profile_with_null_rate(0.02)
    cur = _profile_with_null_rate(0.40)
    findings = check_null_drift(base, cur, CFG)
    assert len(findings) == 1
    assert findings[0].check == "null_rate_drift"
    assert findings[0].severity == Severity.CRITICAL
    assert findings[0].details["delta"] == pytest.approx(0.38)


def test_null_drift_exactly_at_threshold_no_finding():
    base = _profile_with_null_rate(0.0)
    cur = _profile_with_null_rate(0.10)
    assert check_null_drift(base, cur, CFG) == []


def test_null_drift_improvement_no_finding():
    base = _profile_with_null_rate(0.40)
    cur = _profile_with_null_rate(0.02)
    assert check_null_drift(base, cur, CFG) == []


def test_null_drift_ignores_columns_missing_from_baseline():
    base = _profile_with_null_rate(0.0, name="a")
    cur = _profile_with_null_rate(0.50, name="b")
    assert check_null_drift(base, cur, CFG) == []
