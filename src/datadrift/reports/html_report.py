from __future__ import annotations

from datetime import datetime, timezone
from typing import Union

from jinja2 import Environment, PackageLoader, select_autoescape

from .. import __version__
from ..models import DriftReport, ScanReport, summarize

_env = Environment(
    loader=PackageLoader("datadrift.reports", "templates"),
    autoescape=select_autoescape(["html", "jinja"]),
)


def render_html(report: Union[ScanReport, DriftReport]) -> str:
    template_name = (
        "check_report.html.jinja" if isinstance(report, DriftReport)
        else "scan_report.html.jinja"
    )
    template = _env.get_template(template_name)
    return template.render(
        report=report,
        summary=summarize(report.findings),
        version=__version__,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
