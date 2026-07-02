import pandas as pd

from datadrift.models import LogicalType
from datadrift.type_inference import infer_column_type


def test_integer_column():
    assert infer_column_type(pd.Series([1, 2, 3])) == LogicalType.INTEGER


def test_integer_with_nulls_not_promoted_to_float():
    # pandas stores [1, 2, NaN] as float64; logical type must stay integer,
    # otherwise a null appearing in a new file causes spurious type-drift.
    series = pd.Series([1, 2, None])
    assert series.dtype == "float64"
    assert infer_column_type(series) == LogicalType.INTEGER


def test_float_column():
    assert infer_column_type(pd.Series([1.5, 2.25, 3.0])) == LogicalType.FLOAT


def test_numeric_strings_classified_numeric():
    assert infer_column_type(pd.Series(["1", "2", "3"])) == LogicalType.INTEGER
    assert infer_column_type(pd.Series(["1.5", "2.5"])) == LogicalType.FLOAT


def test_boolean_column():
    assert infer_column_type(pd.Series([True, False])) == LogicalType.BOOLEAN
    assert infer_column_type(pd.Series(["true", "false", "TRUE"])) == LogicalType.BOOLEAN


def test_date_column():
    series = pd.Series(["2024-01-05", "2024-02-01", "2024-03-15"])
    assert infer_column_type(series) == LogicalType.DATE


def test_mostly_dates_below_threshold_is_string():
    # 3 of 6 parse as dates -> 50% < 95% threshold.
    series = pd.Series(["2024-01-05", "2024-02-01", "2024-03-15",
                        "not a date", "garbage", "??"])
    assert infer_column_type(series) == LogicalType.STRING


def test_string_column():
    assert infer_column_type(pd.Series(["alice", "bob"])) == LogicalType.STRING


def test_mixed_garbage_is_string():
    assert infer_column_type(pd.Series(["1", "two", "3.0"])) == LogicalType.STRING


def test_all_null_column_is_string():
    assert infer_column_type(pd.Series([None, None])) == LogicalType.STRING
