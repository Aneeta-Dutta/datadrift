from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import Finding, Profile, Severity


def check_category_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    """Flag categorical columns whose value set changed: a new country code,
    a renamed status value, a vanished enum member."""
    findings = []
    for cur_col in current.columns:
        base_col = baseline.column(cur_col.name)
        if base_col is None:
            continue
        if base_col.categories is None or cur_col.categories is None:
            continue
        base_set = set(base_col.categories)
        cur_set = set(cur_col.categories)
        new = sorted(cur_set - base_set)
        missing = sorted(base_set - cur_set)
        if new:
            findings.append(Finding(
                check="category_drift.new_values",
                severity=Severity.WARNING,
                column=cur_col.name,
                message=(
                    f"Column '{cur_col.name}' has {len(new)} value(s) never seen "
                    f"in the baseline: {new}."
                ),
                details={"new_values": new, "baseline_values": base_col.categories},
            ))
        if missing:
            findings.append(Finding(
                check="category_drift.missing_values",
                severity=Severity.WARNING,
                column=cur_col.name,
                message=(
                    f"Column '{cur_col.name}' no longer contains {len(missing)} "
                    f"baseline value(s): {missing}."
                ),
                details={"missing_values": missing, "baseline_values": base_col.categories},
            ))
    return findings
