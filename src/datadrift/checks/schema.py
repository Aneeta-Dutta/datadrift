from __future__ import annotations

from typing import List

from ..config import Thresholds
from ..models import ColumnProfile, Finding, Profile, Severity


def _all_null(profile: Profile, col: ColumnProfile) -> bool:
    return profile.row_count == 0 or col.null_count >= profile.row_count


def check_schema(profile: Profile, cfg: Thresholds) -> List[Finding]:
    """Standalone schema sanity checks (no baseline needed).

    Duplicate/empty header names are reported by the loader from the raw
    header row (see CSVDataSource) — guessing them back from pandas' mangled
    names ("a.1") would false-positive on genuine dotted column names.
    Sources that cannot have these problems (SQLite) simply omit the keys.
    """
    findings = []
    duplicates = profile.source.get("duplicate_headers") or {}
    for name in sorted(duplicates):
        findings.append(Finding(
            check="schema.duplicate_column_name",
            severity=Severity.WARNING,
            column=name,
            message=f"Column name '{name}' appears {duplicates[name]} times in the header.",
            details={"count": duplicates[name]},
        ))
    for position in profile.source.get("unnamed_header_positions") or []:
        findings.append(Finding(
            check="schema.unnamed_column",
            severity=Severity.WARNING,
            column=None,
            message=f"Header position {position} has no column name.",
            details={"position": position},
        ))
    return findings


def check_schema_drift(baseline: Profile, current: Profile, cfg: Thresholds) -> List[Finding]:
    findings = []
    base_names = [c.name for c in baseline.columns]
    cur_names = [c.name for c in current.columns]
    base_pos = {name: i for i, name in enumerate(base_names)}
    cur_pos = {name: i for i, name in enumerate(cur_names)}
    base_set, cur_set = set(base_names), set(cur_names)

    for name in base_names:
        if name not in cur_set:
            findings.append(Finding(
                check="schema_drift.column_removed",
                severity=Severity.CRITICAL,
                column=name,
                message=f"Column '{name}' present in baseline but missing in current file.",
                details={"baseline_position": base_pos[name]},
            ))
    for name in cur_names:
        if name not in base_set:
            findings.append(Finding(
                check="schema_drift.column_added",
                severity=Severity.WARNING,
                column=name,
                message=f"Column '{name}' present in current file but not in baseline.",
                details={"current_position": cur_pos[name]},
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
        # A column with no values has no observable type: comparing it would
        # turn "column arrived empty" (already reported as null_rate_drift)
        # into a spurious critical type change.
        if _all_null(baseline, base_col) or _all_null(current, cur_col):
            continue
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
