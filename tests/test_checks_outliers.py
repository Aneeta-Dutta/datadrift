from datadrift.checks.outliers import check_outlier_drift, check_outliers
from datadrift.config import Thresholds
from datadrift.models import LogicalType, Severity

from conftest import make_column, make_profile

CFG = Thresholds()


def _numeric_col(rate, name="x"):
    return make_column(
        name=name, logical_type=LogicalType.FLOAT,
        outlier_rate=rate, outlier_count=int(rate * 100),
        lower_fence=-10.0, upper_fence=110.0,
    )


def test_no_outliers_no_finding():
    prof = make_profile([_numeric_col(0.0)])
    assert check_outliers(prof, CFG) == []


def test_exactly_at_threshold_no_finding():
    prof = make_profile([_numeric_col(0.02)])
    assert check_outliers(prof, CFG) == []


def test_over_threshold_is_warning():
    prof = make_profile([_numeric_col(0.05)])
    findings = check_outliers(prof, CFG)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert findings[0].check == "outlier_rate"


def test_non_numeric_columns_skipped():
    prof = make_profile([make_column(name="s", logical_type=LogicalType.STRING)])
    assert check_outliers(prof, CFG) == []


def test_outlier_drift_fires():
    base = make_profile([_numeric_col(0.0)])
    cur = make_profile([_numeric_col(0.05)])
    findings = check_outlier_drift(base, cur, CFG)
    assert len(findings) == 1
    assert findings[0].check == "outlier_drift"


def test_outlier_drift_exactly_at_threshold_no_finding():
    base = make_profile([_numeric_col(0.0)])
    cur = make_profile([_numeric_col(0.03)])
    assert check_outlier_drift(base, cur, CFG) == []


def test_outlier_drift_skips_type_changed_columns():
    base = make_profile([make_column(name="x", logical_type=LogicalType.STRING)])
    cur = make_profile([_numeric_col(0.5)])
    assert check_outlier_drift(base, cur, CFG) == []


def test_drift_with_missing_fences_does_not_crash():
    # Older or hand-edited baselines can carry outlier_rate without fences.
    base = make_profile([make_column(name="x", logical_type=LogicalType.FLOAT,
                                     outlier_rate=0.0, outlier_count=0)])
    cur = make_profile([_numeric_col(0.10)])
    findings = check_outlier_drift(base, cur, CFG)
    assert len(findings) == 1
    assert "[n/a]" in findings[0].message
