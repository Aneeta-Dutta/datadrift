from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from . import __version__
from .config import Thresholds
from .exceptions import BaselineExistsError, BaselineNotFoundError
from .models import DriftReport, Finding, Profile
from .checks.categories import check_category_drift
from .checks.duplicates import check_duplicate_drift
from .checks.nulls import check_null_drift
from .checks.outliers import check_outlier_drift
from .checks.row_count import check_row_count_drift
from .checks.schema import check_schema_drift


def save_baseline(profile: Profile, path: str, force: bool = False) -> None:
    baseline_path = Path(path)
    if baseline_path.exists():
        if not force:
            raise BaselineExistsError(
                f"Baseline already exists at {baseline_path}; use --force to overwrite."
            )
        _archive_baseline(baseline_path)
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "datadrift_version": __version__,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": profile.source,
        "profile": profile.to_dict(),
    }
    baseline_path.write_text(json.dumps(payload, indent=2))


def _archive_baseline(baseline_path: Path) -> None:
    """Move the baseline being overwritten into a history/ folder next to it,
    named by its created_at timestamp, so old baselines are never destroyed."""
    try:
        created_at = json.loads(baseline_path.read_text()).get("created_at", "")
    except (json.JSONDecodeError, OSError):
        created_at = ""
    stamp = created_at.replace(":", "").replace("+", "Z") or "unknown"
    history_dir = baseline_path.parent / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    target = history_dir / f"{baseline_path.stem}-{stamp}.json"
    counter = 1
    while target.exists():
        target = history_dir / f"{baseline_path.stem}-{stamp}-{counter}.json"
        counter += 1
    baseline_path.replace(target)


def load_baseline(path: str) -> tuple:
    """Returns (profile, created_at)."""
    baseline_path = Path(path)
    if not baseline_path.exists():
        raise BaselineNotFoundError(
            f"No baseline found at {baseline_path}; run 'datadrift baseline <csv>' first."
        )
    try:
        payload = json.loads(baseline_path.read_text())
        profile = Profile.from_dict(payload["profile"], payload.get("source", {}))
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise BaselineNotFoundError(f"Baseline at {baseline_path} is unreadable: {exc}")
    return profile, payload.get("created_at", "")


def compare(baseline: Profile, current: Profile, cfg: Thresholds,
            baseline_path: str = "", baseline_created_at: str = "") -> DriftReport:
    findings: List[Finding] = []
    findings.extend(check_schema_drift(baseline, current, cfg))
    findings.extend(check_null_drift(baseline, current, cfg))
    findings.extend(check_category_drift(baseline, current, cfg))
    findings.extend(check_duplicate_drift(baseline, current, cfg))
    findings.extend(check_outlier_drift(baseline, current, cfg))
    findings.extend(check_row_count_drift(baseline, current, cfg))
    return DriftReport(
        source=current.source,
        baseline_path=baseline_path,
        baseline_created_at=baseline_created_at,
        current_profile=current,
        findings=findings,
    )
