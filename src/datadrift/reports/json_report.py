from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Union

from .. import __version__
from ..models import DriftReport, ScanReport


def to_json(report: Union[ScanReport, DriftReport]) -> str:
    payload = report.to_dict()
    envelope = {
        "datadrift_version": __version__,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    envelope.update(payload)
    return json.dumps(envelope, indent=2, default=_encode)


def _encode(obj):
    # NaN-safe fallback for numpy scalars pandas may leave behind.
    if hasattr(obj, "item"):
        return obj.item()
    return str(obj)
