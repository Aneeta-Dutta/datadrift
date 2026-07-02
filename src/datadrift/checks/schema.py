from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import Finding, Profile, Severity


def check_schema(profile: Profile, cfg: Thresholds) -> List[Finding]:
    """Standalone schema sanity checks (no baseline needed)."""
    findings = []
    seen = {}
    for i, col in enumerate(profile.columns):
        base_name = col.name
        # pandas renames duplicate headers to name.1, name.2, ...
        if "." in base_name and base_name.rsplit(".", 1)[-1].isdigit():
            base_name = base_name.rsplit(".", 1)[0]
        seen.setdefault(base_name, []).append(i)
    for name, positions in seen.items():
        if len(positions) > 1:
            findings.append(Finding(
                check="schema.duplicate_column_name",
                severity=Severity.WARNING,
                column=name,
                message=f"Column name '{name}' appears {len(positions)} times.",
                details={"positions": positions},
            ))
    for col in profile.columns:
        if col.name.startswith("Unnamed:"):
            findings.append(Finding(
                check="schema.unnamed_column",
                severity=Severity.WARNING,
                column=col.name,
                message=f"Column '{col.name}' has no header name.",
                details={},
            ))
    return findings


def check_schema_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    base_names = [c.name for c in baseline.columns]
    cur_names = [c.name for c in current.columns]
    base_set, cur_set = set(base_names), set(cur_names)

    for name in base_names:
        if name not in cur_set:
            findings.append(Finding(
                check="schema_drift.column_removed",
                severity=Severity.CRITICAL,
                column=name,
                message=f"Column '{name}' present in baseline but missing in current file.",
                details={"baseline_position": base_names.index(name)},
            ))
    for name in cur_names:
        if name not in base_set:
            findings.append(Finding(
                check="schema_drift.column_added",
                severity=Severity.WARNING,
                column=name,
                message=f"Column '{name}' present in current file but not in baseline.",
                details={"current_position": cur_names.index(name)},
            ))

    common = [n for n in base_names if n in cur_set]
    base_order = [n for n in base_names if n in cur_set]
    cur_order = [n for n in cur_names if n in base_set]
    if base_order != cur_order:
        findings.append(Finding(
            check="schema_drift.columns_reordered",
            severity=Severity.WARNING,
            column=None,
            message=(
                "Column order changed: baseline "
                f"{base_order} vs current {cur_order}."
            ),
            details={"baseline_order": base_order, "current_order": cur_order},
        ))

    for name in common:
        base_col = baseline.column(name)
        cur_col = current.column(name)
        if (base_col.date_format and cur_col.date_format
                and base_col.date_format != cur_col.date_format):
            findings.append(Finding(
                check="schema_drift.date_format_changed",
                severity=Severity.CRITICAL,
                column=name,
                message=(
                    f"Date format of '{name}' changed from "
                    f"'{base_col.date_format}' to '{cur_col.date_format}' — "
                    "values still parse, so downstream consumers may be "
                    "misreading dates silently."
                ),
                details={
                    "baseline_format": base_col.date_format,
                    "current_format": cur_col.date_format,
                },
            ))
        base_type = base_col.logical_type
        cur_type = cur_col.logical_type
        if base_type != cur_type:
            findings.append(Finding(
                check="schema_drift.type_changed",
                severity=Severity.CRITICAL,
                column=name,
                message=(
                    f"Column '{name}' changed type from "
                    f"{base_type.value} to {cur_type.value}."
                ),
                details={"baseline_type": base_type.value, "current_type": cur_type.value},
            ))
    return findings
