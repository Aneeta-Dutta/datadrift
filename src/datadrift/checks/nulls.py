from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import Finding, Profile, Severity


def check_null_rates(profile: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    for col in profile.columns:
        if col.null_rate > cfg.null_critical:
            severity = Severity.CRITICAL
        elif col.null_rate > cfg.null_warn:
            severity = Severity.WARNING
        else:
            severity = Severity.OK
        if severity is Severity.OK:
            continue
        findings.append(Finding(
            check="null_rate",
            severity=severity,
            column=col.name,
            message=(
                f"Column '{col.name}' has {col.null_rate:.1%} nulls "
                f"({col.null_count} of {profile.row_count} rows)."
            ),
            details={
                "null_count": col.null_count,
                "null_rate": col.null_rate,
                "warn_threshold": cfg.null_warn,
                "critical_threshold": cfg.null_critical,
            },
        ))
    return findings


def check_null_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    for cur_col in current.columns:
        base_col = baseline.column(cur_col.name)
        if base_col is None:
            continue  # schema drift check reports added columns
        delta = cur_col.null_rate - base_col.null_rate
        if delta > cfg.null_drift_threshold:
            findings.append(Finding(
                check="null_rate_drift",
                severity=Severity.CRITICAL,
                column=cur_col.name,
                message=(
                    f"Null rate of '{cur_col.name}' increased from "
                    f"{base_col.null_rate:.1%} to {cur_col.null_rate:.1%} "
                    f"(+{delta * 100:.1f} pts), exceeds threshold of "
                    f"{cfg.null_drift_threshold * 100:.1f} pts."
                ),
                details={
                    "baseline_null_rate": base_col.null_rate,
                    "current_null_rate": cur_col.null_rate,
                    "delta": delta,
                    "threshold": cfg.null_drift_threshold,
                },
            ))
    return findings
