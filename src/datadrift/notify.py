from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

from .models import DriftReport, summarize


def notify_webhook(url: str, report: DriftReport, timeout: float = 10.0) -> bool:
    """POST a JSON summary of a drift report. Includes a top-level "text"
    field so plain Slack/Teams incoming webhooks render it without setup.
    Failures are reported on stderr but never change the exit code — a broken
    notifier must not mask (or fake) a data problem."""
    counts = summarize(report.findings)
    lines = [
        f"datadrift: {report.overall_status.value.upper()} — "
        f"{report.source.get('path', '?')} vs baseline {report.baseline_path} "
        f"({counts['critical']} critical, {counts['warning']} warning)"
    ]
    for f in sorted(report.findings, key=lambda f: -f.severity.rank)[:10]:
        # Collapse whitespace: column names from a quoted CSV header can
        # contain newlines that would forge fake finding bullets.
        message = " ".join(f.message.split())
        lines.append(f"• [{f.severity.value.upper()}] {message}")
    payload = {
        "text": "\n".join(lines),
        "overall_status": report.overall_status.value,
        "summary": counts,
        "source": report.source,
        "baseline_path": report.baseline_path,
        "findings": [f.to_dict() for f in report.findings],
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
        return True
    except (urllib.error.URLError, OSError) as exc:
        print(f"warning: webhook notification failed: {exc}", file=sys.stderr)
        return False
