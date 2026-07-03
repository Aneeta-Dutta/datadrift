from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import ColumnProfile, Finding, Profile, Severity


def _fences(col: ColumnProfile) -> str:
    # Fences can be None on loaded baselines (older versions, hand-edited
    # JSON, or non-finite stats stored as null) — never assume presence.
    if col.lower_fence is None or col.upper_fence is None:
        return "[n/a]"
    return f"[{col.lower_fence:.4g}, {col.upper_fence:.4g}]"


def check_outliers(profile: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    for col in profile.columns:
        if not col.is_numeric or col.outlier_rate is None:
            continue
        if col.outlier_rate > cfg.outlier_rate_warn:
            findings.append(Finding(
                check="outlier_rate",
                severity=Severity.WARNING,
                column=col.name,
                message=(
                    f"Column '{col.name}' has {col.outlier_count} outliers "
                    f"({col.outlier_rate:.1%}) outside IQR fences {_fences(col)}."
                ),
                details={
                    "outlier_count": col.outlier_count,
                    "outlier_rate": col.outlier_rate,
                    "lower_fence": col.lower_fence,
                    "upper_fence": col.upper_fence,
                    "threshold": cfg.outlier_rate_warn,
                },
            ))
    return findings


def check_outlier_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    for cur_col in current.columns:
        base_col = baseline.column(cur_col.name)
        if base_col is None or not cur_col.is_numeric or not base_col.is_numeric:
            continue
        if cur_col.outlier_rate is None or base_col.outlier_rate is None:
            continue
        delta = cur_col.outlier_rate - base_col.outlier_rate
        if delta > cfg.outlier_rate_drift_threshold:
            findings.append(Finding(
                check="outlier_drift",
                severity=Severity.WARNING,
                column=cur_col.name,
                message=(
                    f"Outlier rate of '{cur_col.name}' increased from "
                    f"{base_col.outlier_rate:.1%} to {cur_col.outlier_rate:.1%} "
                    f"(+{delta * 100:.1f} pts); fences moved from "
                    f"{_fences(base_col)} to {_fences(cur_col)}."
                ),
                details={
                    "baseline_outlier_rate": base_col.outlier_rate,
                    "current_outlier_rate": cur_col.outlier_rate,
                    "delta": delta,
                    "threshold": cfg.outlier_rate_drift_threshold,
                    "baseline_fences": [base_col.lower_fence, base_col.upper_fence],
                    "current_fences": [cur_col.lower_fence, cur_col.upper_fence],
                },
            ))
    return findings
