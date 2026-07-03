from __future__ import annotations

import warnings

import pandas as pd
from pandas.api import types as ptypes

from .models import NUMERIC_TYPES, LogicalType

# Fraction of non-null values that must parse as datetime to classify as DATE.
DATE_PARSE_THRESHOLD = 0.95

# Date parsing is by far the most expensive inference step (the flexible
# parser plus up to 11 format candidates would otherwise re-parse the full
# column each time). A deterministic, evenly spaced sample decides instead.
DATE_SAMPLE_SIZE = 1000


def _spread_sample(series: pd.Series, n: int = DATE_SAMPLE_SIZE) -> pd.Series:
    if len(series) <= n:
        return series
    step = len(series) // n
    return series.iloc[::step]

_BOOL_TOKENS = {"true", "false", "t", "f", "yes", "no", "y", "n", "0", "1"}
_STRICT_BOOL_TOKENS = {"true", "false", "t", "f", "yes", "no"}


def infer_column_type(series: pd.Series) -> LogicalType:
    """Classify a column into a logical type based on its non-null values.

    Deliberately independent of the raw pandas dtype: a single NaN promotes an
    int64 column to float64, which would otherwise produce spurious
    "type changed" drift between files with different null patterns.
    """
    non_null = series.dropna()
    if non_null.empty:
        return LogicalType.STRING

    if ptypes.is_bool_dtype(series):
        return LogicalType.BOOLEAN

    if ptypes.is_numeric_dtype(series):
        return LogicalType.INTEGER if _all_integral(non_null) else LogicalType.FLOAT

    if ptypes.is_datetime64_any_dtype(series):
        return LogicalType.DATE

    # Object/string column: try to parse the values.
    as_str = non_null.astype(str).str.strip()

    lowered = as_str.str.lower()
    if lowered.isin(_BOOL_TOKENS).all() and lowered.isin(_STRICT_BOOL_TOKENS).any():
        return LogicalType.BOOLEAN

    numeric = pd.to_numeric(as_str, errors="coerce")
    if numeric.notna().all():
        return LogicalType.INTEGER if _all_integral(numeric) else LogicalType.FLOAT

    sample = _spread_sample(as_str)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(sample, errors="coerce")
    if parsed.notna().mean() >= DATE_PARSE_THRESHOLD:
        return LogicalType.DATE

    return LogicalType.STRING


def _all_integral(numeric: pd.Series) -> bool:
    try:
        return bool((numeric == numeric.round()).all())
    except (TypeError, ValueError):
        return False


def is_numeric_type(logical_type: LogicalType) -> bool:
    return logical_type in NUMERIC_TYPES


# Candidate formats tried in order; first one parsing >= DATE_PARSE_THRESHOLD
# of non-null values wins. Ambiguous days/months (01/02/2024) therefore
# resolve consistently between baseline and current runs.
DATE_FORMAT_CANDIDATES = [
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%m-%d-%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%b %d, %Y",
    "%d %b %Y",
]


def detect_date_format(series: pd.Series) -> "str | None":
    """Return the strftime format matching >=95% of non-null values, or None.

    Only meaningful for columns whose logical type is DATE; a None result
    means the values parse only via pandas' flexible inference, so format
    drift cannot be asserted for them.
    """
    non_null = series.dropna()
    if non_null.empty or ptypes.is_datetime64_any_dtype(series) \
            or ptypes.is_numeric_dtype(series) or ptypes.is_bool_dtype(series):
        return None
    as_str = _spread_sample(non_null.astype(str).str.strip())
    for fmt in DATE_FORMAT_CANDIDATES:
        parsed = pd.to_datetime(as_str, format=fmt, errors="coerce")
        if parsed.notna().mean() >= DATE_PARSE_THRESHOLD:
            return fmt
    return None
