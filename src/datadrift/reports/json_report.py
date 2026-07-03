from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any, Union

from .. import __version__
from ..models import DriftReport, ScanReport


def sanitize_floats(obj: Any) -> Any:
    """Replace non-finite floats with None so output is valid strict JSON —
    json.dumps would otherwise emit bare NaN/Infinity tokens that jq,
    JSON.parse, and other RFC 8259 parsers reject."""
    if isinstance(obj, dict):
        return {k: sanitize_floats(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_floats(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


def to_json(report: Union[ScanReport, DriftReport]) -> str:
    payload = report.to_dict()
    envelope = {
        "datadrift_version": __version__,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    envelope.update(payload)
    return json.dumps(sanitize_floats(envelope), indent=2, default=_encode)


def _encode(obj):
    # NaN-safe fallback for numpy scalars pandas may leave behind.
    if hasattr(obj, "item"):
        return obj.item()
    return str(obj)
