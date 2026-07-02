from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import Finding, Profile, Severity


def check_row_count_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    if baseline.row_count == 0:
        return []
    pct_change = (current.row_count - baseline.row_count) / baseline.row_count
    if abs(pct_change) <= cfg.row_count_drift_threshold:
        return []
    return [Finding(
        check="row_count_drift",
        severity=Severity.WARNING,
        column=None,
        message=(
            f"Row count changed from {baseline.row_count} to {current.row_count} "
            f"({pct_change:+.1%}), exceeds threshold of "
            f"{cfg.row_count_drift_threshold:.0%}."
        ),
        details={
            "baseline_rows": baseline.row_count,
            "current_rows": current.row_count,
            "pct_change": pct_change,
            "threshold": cfg.row_count_drift_threshold,
        },
    )]
