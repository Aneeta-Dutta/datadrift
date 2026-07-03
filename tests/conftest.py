from pathlib import Path

import pytest

from datadrift.loader import CSVDataSource
from datadrift.models import ColumnProfile, LogicalType, Profile
from datadrift.profiler import profile

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def baseline_csv() -> Path:
    return FIXTURES / "baseline.csv"


@pytest.fixture
def drifted_csv() -> Path:
    return FIXTURES / "drifted.csv"


@pytest.fixture
def empty_csv() -> Path:
    return FIXTURES / "empty.csv"


def profile_csv(path) -> Profile:
    source = CSVDataSource(str(path))
    return profile(source.load(), source.describe())


@pytest.fixture
def baseline_profile(baseline_csv) -> Profile:
    return profile_csv(baseline_csv)


@pytest.fixture
def drifted_profile(drifted_csv) -> Profile:
    return profile_csv(drifted_csv)


def make_column(name="col", logical_type=LogicalType.FLOAT, null_rate=0.0,
                null_count=0, distinct_count=10, outlier_rate=None,
                outlier_count=None, **numeric) -> ColumnProfile:
    col = ColumnProfile(
        name=name, logical_type=logical_type, null_count=null_count,
        null_rate=null_rate, distinct_count=distinct_count,
        outlier_rate=outlier_rate, outlier_count=outlier_count,
    )
    for key, value in numeric.items():
        setattr(col, key, value)
    return col


def make_profile(columns, row_count=100, duplicate_row_count=0, source=None) -> Profile:
    return Profile(
        source=source or {"type": "csv", "path": "synthetic.csv"},
        row_count=row_count,
        duplicate_row_count=duplicate_row_count,
        duplicate_rate=duplicate_row_count / row_count if row_count else 0.0,
        columns=columns,
    )
