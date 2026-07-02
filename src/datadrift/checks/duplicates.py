from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import Finding, Profile, Severity


def check_duplicate_rate(profile: Profile, cfg: Thresholds) -> List[Finding]:
    rate = profile.duplicate_rate
    if rate > cfg.duplicate_critical:
        severity = Severity.CRITICAL
    elif rate > cfg.duplicate_warn:
        severity = Severity.WARNING
    else:
        return []
    return [Finding(
        check="duplicate_rate",
        severity=severity,
        column=None,
        message=(
            f"{profile.duplicate_row_count} duplicate rows "
            f"({rate:.1%} of {profile.row_count} rows)."
        ),
        details={
            "duplicate_row_count": profile.duplicate_row_count,
            "duplicate_rate": rate,
            "warn_threshold": cfg.duplicate_warn,
            "critical_threshold": cfg.duplicate_critical,
        },
    )]


def check_duplicate_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    delta = current.duplicate_rate - baseline.duplicate_rate
    if delta <= cfg.duplicate_drift_threshold:
        return []
    return [Finding(
        check="duplicate_rate_drift",
        severity=Severity.WARNING,
        column=None,
        message=(
            f"Duplicate row rate increased from {baseline.duplicate_rate:.1%} "
            f"to {current.duplicate_rate:.1%} (+{delta * 100:.1f} pts)."
        ),
        details={
            "baseline_rate": baseline.duplicate_rate,
            "current_rate": current.duplicate_rate,
            "delta": delta,
            "threshold": cfg.duplicate_drift_threshold,
        },
    )]
