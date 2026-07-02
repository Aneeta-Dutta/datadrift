import pandas as pd
import pytest

from datadrift.models import LogicalType
from datadrift.profiler import profile

META = {"type": "csv", "path": "test.csv"}


def test_baseline_profile_shape(baseline_profile):
    prof = baseline_profile
    assert prof.row_count == 20
    assert prof.duplicate_row_count == 0
    assert prof.duplicate_rate == 0.0
    assert [c.name for c in prof.columns] == [
        "order_id", "customer_email", "signup_date", "country", "order_total"
    ]


def test_baseline_logical_types(baseline_profile):
    types = {c.name: c.logical_type for c in baseline_profile.columns}
    assert types["order_id"] == LogicalType.INTEGER
    assert types["customer_email"] == LogicalType.STRING
    assert types["signup_date"] == LogicalType.DATE
    assert types["country"] == LogicalType.STRING
    assert types["order_total"] == LogicalType.FLOAT


def test_schema_preserves_column_order(baseline_profile):
    positions = [entry["position"] for entry in baseline_profile.schema]
    assert positions == [0, 1, 2, 3, 4]


def test_iqr_fences_hand_computed():
    # Sorted values 1..8: q1 = 2.75, q3 = 6.25 (linear interpolation),
    # iqr = 3.5, fences = [-2.5, 11.5].
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8]})
    col = profile(df, META).column("x")
    assert col.q1 == pytest.approx(2.75)
    assert col.q3 == pytest.approx(6.25)
    assert col.iqr == pytest.approx(3.5)
    assert col.lower_fence == pytest.approx(-2.5)
    assert col.upper_fence == pytest.approx(11.5)
    assert col.outlier_count == 0


def test_outlier_detected_beyond_fence():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 1000]})
    col = profile(df, META).column("x")
    assert col.outlier_count == 1
    assert col.outlier_rate == pytest.approx(1 / 8)


def test_duplicate_rows_counted():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    prof = profile(df, META)
    assert prof.duplicate_row_count == 1
    assert prof.duplicate_rate == pytest.approx(1 / 3)


def test_null_stats():
    df = pd.DataFrame({"a": [1, None, None, 4]})
    col = profile(df, META).column("a")
    assert col.null_count == 2
    assert col.null_rate == pytest.approx(0.5)


def test_empty_file_no_division_by_zero(empty_csv):
    from datadrift.loader import CSVDataSource
    df = CSVDataSource(str(empty_csv)).load()
    prof = profile(df, META)
    assert prof.row_count == 0
    assert prof.duplicate_rate == 0.0
    for col in prof.columns:
        assert col.null_rate == 0.0


def test_non_numeric_column_has_no_numeric_stats(baseline_profile):
    col = baseline_profile.column("customer_email")
    assert col.min is None
    assert col.q1 is None
    assert "min" not in col.to_dict()
