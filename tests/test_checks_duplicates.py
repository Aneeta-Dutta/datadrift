from datadrift.checks.duplicates import check_duplicate_drift, check_duplicate_rate
from datadrift.config import Thresholds
from datadrift.models import Severity

from conftest import make_column, make_profile

CFG = Thresholds()


def _profile_with_dupes(count, rows=100):
    return make_profile([make_column()], row_count=rows, duplicate_row_count=count)


def test_no_duplicates_no_finding():
    assert check_duplicate_rate(_profile_with_dupes(0), CFG) == []


def test_exactly_at_warn_threshold_no_finding():
    assert check_duplicate_rate(_profile_with_dupes(1, rows=100), CFG) == []


def test_over_warn_threshold_is_warning():
    findings = check_duplicate_rate(_profile_with_dupes(2, rows=100), CFG)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert findings[0].column is None


def test_over_critical_threshold_is_critical():
    findings = check_duplicate_rate(_profile_with_dupes(10, rows=100), CFG)
    assert findings[0].severity == Severity.CRITICAL


def test_duplicate_drift_fires():
    base = _profile_with_dupes(0)
    cur = _profile_with_dupes(10, rows=100)
    findings = check_duplicate_drift(base, cur, CFG)
    assert len(findings) == 1
    assert findings[0].check == "duplicate_rate_drift"


def test_duplicate_drift_exactly_at_threshold_no_finding():
    base = _profile_with_dupes(0)
    cur = _profile_with_dupes(5, rows=100)
    assert check_duplicate_drift(base, cur, CFG) == []
