from __future__ import annotations

import sys
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import List

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from .exceptions import DataDriftError


@dataclass
class Thresholds:
    # Standalone (scan) thresholds
    null_warn: float = 0.05
    null_critical: float = 0.20
    duplicate_warn: float = 0.01
    duplicate_critical: float = 0.05
    outlier_iqr_multiplier: float = 1.5
    outlier_rate_warn: float = 0.02

    # Drift (check) thresholds
    null_drift_threshold: float = 0.10  # percentage-point jump in null rate
    row_count_drift_threshold: float = 0.20  # fractional change
    duplicate_drift_threshold: float = 0.05  # percentage-point jump in duplicate rate
    outlier_rate_drift_threshold: float = 0.03  # percentage-point jump in outlier rate


@dataclass
class Config:
    thresholds: Thresholds = field(default_factory=Thresholds)
    # Columns dropped right after load, before profiling. Applies to both
    # baseline creation and checks — regenerate the baseline after changing it.
    ignore_columns: List[str] = field(default_factory=list)


DEFAULT_BASELINE_PATH = ".datadrift/baseline.json"
DEFAULT_OUTPUT_DIR = "datadrift-report"
DEFAULT_CONFIG_FILE = "datadrift.toml"

_THRESHOLD_FIELDS = {f.name for f in fields(Thresholds)}


def load_config(path: str | None = None) -> Config:
    """Load datadrift.toml. An explicit path must exist; the default path is
    optional and silently skipped when absent."""
    explicit = path is not None
    config_path = Path(path or DEFAULT_CONFIG_FILE)
    if not config_path.exists():
        if explicit:
            raise DataDriftError(f"Config file not found: {config_path}")
        return Config()
    try:
        data = tomllib.loads(config_path.read_text())
    except tomllib.TOMLDecodeError as exc:
        raise DataDriftError(f"Invalid TOML in {config_path}: {exc}")

    cfg = Config()
    for key, value in data.get("thresholds", {}).items():
        if key not in _THRESHOLD_FIELDS:
            raise DataDriftError(
                f"Unknown threshold '{key}' in {config_path}; "
                f"valid keys: {sorted(_THRESHOLD_FIELDS)}"
            )
        # bool is an int subclass: `null_warn = true` would silently become
        # 1.0 and disable the check.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise DataDriftError(
                f"Threshold '{key}' in {config_path} must be a number, got {value!r}."
            )
        setattr(cfg.thresholds, key, float(value))
    ignore = data.get("ignore_columns", [])
    if not isinstance(ignore, list):
        raise DataDriftError(f"'ignore_columns' in {config_path} must be a list.")
    cfg.ignore_columns = [str(c) for c in ignore]
    return cfg
