from datadrift.checks.categories import check_category_drift
from datadrift.config import Thresholds
from datadrift.models import LogicalType, Severity

from conftest import make_column, make_profile

CFG = Thresholds()


def _cat_col(values, name="country"):
    return make_column(name=name, logical_type=LogicalType.STRING,
                       distinct_count=len(values), categories=sorted(values))


def test_same_categories_no_finding():
    base = make_profile([_cat_col(["US", "CA"])])
    cur = make_profile([_cat_col(["US", "CA"])])
    assert check_category_drift(base, cur, CFG) == []


def test_new_value_flagged():
    base = make_profile([_cat_col(["US", "CA"])])
    cur = make_profile([_cat_col(["US", "CA", "XX"])])
    findings = check_category_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["category_drift.new_values"]
    assert findings[0].severity == Severity.WARNING
    assert findings[0].details["new_values"] == ["XX"]


def test_missing_value_flagged():
    base = make_profile([_cat_col(["US", "CA", "GB"])])
    cur = make_profile([_cat_col(["US", "CA"])])
    findings = check_category_drift(base, cur, CFG)
    assert [f.check for f in findings] == ["category_drift.missing_values"]
    assert findings[0].details["missing_values"] == ["GB"]


def test_both_directions_reported_separately():
    base = make_profile([_cat_col(["pending", "shipped"])])
    cur = make_profile([_cat_col(["pending", "delivered"])])
    checks = {f.check for f in check_category_drift(base, cur, CFG)}
    assert checks == {"category_drift.new_values", "category_drift.missing_values"}


def test_non_categorical_columns_skipped():
    # High-cardinality columns (emails, ids) have categories=None.
    base = make_profile([make_column(name="email", logical_type=LogicalType.STRING)])
    cur = make_profile([make_column(name="email", logical_type=LogicalType.STRING)])
    assert check_category_drift(base, cur, CFG) == []


def test_column_missing_from_baseline_skipped():
    base = make_profile([_cat_col(["US"], name="a")])
    cur = make_profile([_cat_col(["US", "XX"], name="b")])
    assert check_category_drift(base, cur, CFG) == []


def test_categories_profiled_and_compared_end_to_end(baseline_profile):
    country = baseline_profile.column("country")
    assert country.categories == ["CA", "DE", "FR", "GB", "US"]
    # Unique-per-row columns must not be treated as categorical.
    assert baseline_profile.column("customer_email").categories is None
    assert baseline_profile.column("order_total").categories is None
