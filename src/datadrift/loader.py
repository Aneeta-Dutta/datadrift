from __future__ import annotations

import csv
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from .exceptions import DataDriftError, EmptyDataError


class DataSource(ABC):
    """A source of tabular data. v1 ships CSVDataSource only; a future
    SQLDataSource implements the same two methods and nothing downstream
    (profiler, checks, baseline, reports) needs to change."""

    @abstractmethod
    def load(self) -> pd.DataFrame:
        ...

    @abstractmethod
    def describe(self) -> Dict[str, Any]:
        """Metadata identifying the source, e.g. {"type": "csv", "path": "..."}."""
        ...


class CSVDataSource(DataSource):
    def __init__(self, path: str):
        self.path = Path(path)
        self._header_issues: Dict[str, Any] = {}

    def load(self) -> pd.DataFrame:
        if not self.path.exists():
            raise DataDriftError(f"File not found: {self.path}")
        self._header_issues = self._analyze_header()
        try:
            df = pd.read_csv(self.path, skip_blank_lines=True)
        except pd.errors.EmptyDataError:
            raise EmptyDataError(f"CSV has no columns: {self.path}")
        except Exception as exc:
            raise DataDriftError(f"Failed to parse CSV {self.path}: {exc}")
        return df

    def _analyze_header(self) -> Dict[str, Any]:
        """Read the raw header row. pandas mangles duplicate names ("a" →
        "a.1") and invents "Unnamed: N" for empty cells, so duplicates and
        blanks must be detected here, before the mangling — guessing them
        back from mangled names false-positives on genuine dotted columns."""
        try:
            with open(self.path, newline="", encoding="utf-8", errors="replace") as fh:
                header = next(csv.reader(fh), [])
        except OSError:
            return {}
        counts: Dict[str, int] = {}
        for name in header:
            counts[name] = counts.get(name, 0) + 1
        issues: Dict[str, Any] = {}
        duplicates = {n: c for n, c in counts.items() if c > 1 and n.strip()}
        unnamed = [i for i, n in enumerate(header) if not n.strip()]
        if duplicates:
            issues["duplicate_headers"] = duplicates
        if unnamed:
            issues["unnamed_header_positions"] = unnamed
        return issues

    def describe(self) -> Dict[str, Any]:
        meta: Dict[str, Any] = {"type": "csv", "path": str(self.path)}
        meta.update(self._header_issues)
        return meta


class SQLiteDataSource(DataSource):
    """Reads a whole table from a SQLite database file. Uses only the stdlib
    sqlite3 driver — the first proof of the DataSource extension point."""

    def __init__(self, path: str, table: str):
        self.path = Path(path)
        self.table = table

    def load(self) -> pd.DataFrame:
        if not self.path.exists():
            raise DataDriftError(f"File not found: {self.path}")
        try:
            with sqlite3.connect(self.path) as conn:
                tables = {
                    row[0] for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                if self.table not in tables:
                    raise DataDriftError(
                        f"Table '{self.table}' not found in {self.path}; "
                        f"available: {sorted(tables)}"
                    )
                df = pd.read_sql_query(f'SELECT * FROM "{self.table}"', conn)
        except sqlite3.Error as exc:
            raise DataDriftError(f"Failed to read SQLite database {self.path}: {exc}")
        if df.columns.empty:
            raise EmptyDataError(f"Table '{self.table}' in {self.path} has no columns.")
        return df

    def describe(self) -> Dict[str, Any]:
        return {"type": "sqlite", "path": str(self.path), "table": self.table}
