from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    OK = "ok"
    WARNING = "warning"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return {"ok": 0, "warning": 1, "critical": 2}[self.value]


class LogicalType(str, Enum):
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    STRING = "string"


NUMERIC_TYPES = {LogicalType.INTEGER, LogicalType.FLOAT}


@dataclass
class ColumnProfile:
    name: str
    logical_type: LogicalType
    null_count: int
    null_rate: float
    distinct_count: int
    # Numeric-only stats; None for non-numeric columns.
    min: Optional[float] = None
    max: Optional[float] = None
    mean: Optional[float] = None
    median: Optional[float] = None
    q1: Optional[float] = None
    q3: Optional[float] = None
    iqr: Optional[float] = None
    lower_fence: Optional[float] = None
    upper_fence: Optional[float] = None
    outlier_count: Optional[int] = None
    outlier_rate: Optional[float] = None
    # Low-cardinality string/boolean columns only: sorted distinct values.
    categories: Optional[List[str]] = None
    # Date columns only: dominant strftime format, if one clearly matches.
    date_format: Optional[str] = None

    @property
    def is_numeric(self) -> bool:
        return self.logical_type in NUMERIC_TYPES

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "logical_type": self.logical_type.value,
            "null_count": self.null_count,
            "null_rate": self.null_rate,
            "distinct_count": self.distinct_count,
        }
        if self.is_numeric:
            d.update(
                min=self.min, max=self.max, mean=self.mean, median=self.median,
                q1=self.q1, q3=self.q3, iqr=self.iqr,
                lower_fence=self.lower_fence, upper_fence=self.upper_fence,
                outlier_count=self.outlier_count, outlier_rate=self.outlier_rate,
            )
        if self.categories is not None:
            d["categories"] = self.categories
        if self.date_format is not None:
            d["date_format"] = self.date_format
        return d

    @classmethod
    def from_dict(cls, name: str, d: Dict[str, Any]) -> "ColumnProfile":
        return cls(
            name=name,
            logical_type=LogicalType(d["logical_type"]),
            null_count=d["null_count"],
            null_rate=d["null_rate"],
            distinct_count=d["distinct_count"],
            min=d.get("min"),
            max=d.get("max"),
            mean=d.get("mean"),
            median=d.get("median"),
            q1=d.get("q1"),
            q3=d.get("q3"),
            iqr=d.get("iqr"),
            lower_fence=d.get("lower_fence"),
            upper_fence=d.get("upper_fence"),
            outlier_count=d.get("outlier_count"),
            outlier_rate=d.get("outlier_rate"),
            categories=d.get("categories"),
            date_format=d.get("date_format"),
        )


@dataclass
class Profile:
    source: Dict[str, Any]
    row_count: int
    duplicate_row_count: int
    duplicate_rate: float
    columns: List[ColumnProfile]  # in file order

    @property
    def schema(self) -> List[Dict[str, Any]]:
        return [
            {"position": i, "name": c.name, "logical_type": c.logical_type.value}
            for i, c in enumerate(self.columns)
        ]

    def column(self, name: str) -> Optional[ColumnProfile]:
        # Cached lookup: every drift check calls this per column, which
        # would otherwise make comparisons O(columns²) on wide files.
        index = self.__dict__.get("_column_index")
        if index is None or len(index) != len(self.columns):
            index = {c.name: c for c in self.columns}
            self.__dict__["_column_index"] = index
        return index.get(name)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "row_count": self.row_count,
            "duplicate_row_count": self.duplicate_row_count,
            "duplicate_rate": self.duplicate_rate,
            "schema": self.schema,
            "columns": {c.name: c.to_dict() for c in self.columns},
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any], source: Dict[str, Any]) -> "Profile":
        ordered_names = [entry["name"] for entry in sorted(d["schema"], key=lambda e: e["position"])]
        columns = [ColumnProfile.from_dict(name, d["columns"][name]) for name in ordered_names]
        return cls(
            source=source,
            row_count=d["row_count"],
            duplicate_row_count=d["duplicate_row_count"],
            duplicate_rate=d["duplicate_rate"],
            columns=columns,
        )


@dataclass
class Finding:
    check: str
    severity: Severity
    column: Optional[str]
    message: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check": self.check,
            "severity": self.severity.value,
            "column": self.column,
            "message": self.message,
            "details": self.details,
        }


def overall_status(findings: List[Finding]) -> Severity:
    worst = Severity.OK
    for f in findings:
        if f.severity.rank > worst.rank:
            worst = f.severity
    return worst


def summarize(findings: List[Finding]) -> Dict[str, int]:
    counts = {"ok": 0, "warning": 0, "critical": 0}
    for f in findings:
        counts[f.severity.value] += 1
    return counts


@dataclass
class ScanReport:
    source: Dict[str, Any]
    profile: Profile
    findings: List[Finding]

    @property
    def overall_status(self) -> Severity:
        return overall_status(self.findings)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "overall_status": self.overall_status.value,
            "summary": summarize(self.findings),
            "findings": [f.to_dict() for f in self.findings],
            "profile": self.profile.to_dict(),
        }


@dataclass
class DriftReport:
    source: Dict[str, Any]
    baseline_path: str
    baseline_created_at: str
    current_profile: Profile
    findings: List[Finding]

    @property
    def overall_status(self) -> Severity:
        return overall_status(self.findings)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "baseline_path": self.baseline_path,
            "baseline_created_at": self.baseline_created_at,
            "overall_status": self.overall_status.value,
            "summary": summarize(self.findings),
            "findings": [f.to_dict() for f in self.findings],
            "current_profile": self.current_profile.to_dict(),
        }
