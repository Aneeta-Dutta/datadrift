from datadrift.checks.row_count import check_row_count_drift
from datadrift.config import Thresholds

from conftest import make_column, make_profile

CFG = Thresholds()


def _prof(rows):
    return make_profile([make_column()], row_count=rows)


def test_no_change_no_finding():
    assert check_row_count_drift(_prof(100), _prof(100), CFG) == []


def test_exactly_at_threshold_no_finding():
    assert check_row_count_drift(_prof(100), _prof(120), CFG) == []
    assert check_row_count_drift(_prof(100), _prof(80), CFG) == []


def test_growth_over_threshold_fires():
    findings = check_row_count_drift(_prof(100), _prof(121), CFG)
    assert len(findings) == 1
    assert findings[0].check == "row_count_drift"
    assert findings[0].details["pct_change"] > 0


def test_shrinkage_over_threshold_fires():
    findings = check_row_count_drift(_prof(100), _prof(79), CFG)
    assert len(findings) == 1
    assert findings[0].details["pct_change"] < 0


def test_empty_baseline_no_crash():
    assert check_row_count_drift(_prof(0), _prof(100), CFG) == []
