from __future__ import annotations

import math
from typing import Any, Dict, Optional

import pandas as pd

from .models import ColumnProfile, LogicalType, Profile
from .type_inference import detect_date_format, infer_column_type, is_numeric_type

# A string/boolean column is treated as categorical (distinct values tracked
# for drift) when it has few distinct values that repeat across rows.
CATEGORY_MAX_DISTINCT = 20
CATEGORY_MAX_DISTINCT_RATIO = 0.5


def profile(df: pd.DataFrame, source_meta: Dict[str, Any],
            iqr_multiplier: float = 1.5) -> Profile:
    row_count = len(df)
    duplicate_row_count = int(df.duplicated().sum()) if row_count else 0
    duplicate_rate = duplicate_row_count / row_count if row_count else 0.0

    columns = [
        _profile_column(df[name], row_count, iqr_multiplier)
        for name in df.columns
    ]
    return Profile(
        source=source_meta,
        row_count=row_count,
        duplicate_row_count=duplicate_row_count,
        duplicate_rate=duplicate_rate,
        columns=columns,
    )


def _profile_column(series: pd.Series, row_count: int,
                    iqr_multiplier: float) -> ColumnProfile:
    logical_type = infer_column_type(series)
    null_count = int(series.isna().sum())
    null_rate = null_count / row_count if row_count else 0.0
    distinct_count = int(series.nunique(dropna=True))

    col = ColumnProfile(
        name=str(series.name),
        logical_type=logical_type,
        null_count=null_count,
        null_rate=null_rate,
        distinct_count=distinct_count,
    )

    if is_numeric_type(logical_type):
        numeric = _as_numeric(series)
        non_null = numeric.dropna()
        if not non_null.empty:
            q1 = float(non_null.quantile(0.25))
            q3 = float(non_null.quantile(0.75))
            iqr = q3 - q1
            lower = q1 - iqr_multiplier * iqr
            upper = q3 + iqr_multiplier * iqr
            outliers = int(((non_null < lower) | (non_null > upper)).sum())
            # Non-finite stats (a column containing inf, or NaN quantiles)
            # are stored as None: JSON has no representation for them and
            # NaN comparisons would silently disable drift checks.
            col.min = _finite(float(non_null.min()))
            col.max = _finite(float(non_null.max()))
            col.mean = _finite(float(non_null.mean()))
            col.median = _finite(float(non_null.median()))
            col.q1 = _finite(q1)
            col.q3 = _finite(q3)
            col.iqr = _finite(iqr)
            col.lower_fence = _finite(lower)
            col.upper_fence = _finite(upper)
            col.outlier_count = outliers
            col.outlier_rate = outliers / len(non_null)
        else:
            col.outlier_count = 0
            col.outlier_rate = 0.0
    elif logical_type == LogicalType.DATE:
        col.date_format = detect_date_format(series)
    elif logical_type in (LogicalType.STRING, LogicalType.BOOLEAN):
        non_null = series.dropna()
        if (0 < distinct_count <= CATEGORY_MAX_DISTINCT
                and distinct_count <= CATEGORY_MAX_DISTINCT_RATIO * len(non_null)):
            col.categories = sorted(
                non_null.astype(str).str.strip().unique().tolist()
            )
    return col


def _finite(x: float) -> Optional[float]:
    return x if math.isfinite(x) else None


def _as_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series
    return pd.to_numeric(series.astype(str).str.strip(), errors="coerce")
