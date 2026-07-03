import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from datadrift.baseline import compare
from datadrift.config import Thresholds
from datadrift.notify import notify_webhook

CFG = Thresholds()


@pytest.fixture
def webhook_server():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append(json.loads(body))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/hook", received
    server.shutdown()


def test_webhook_posts_summary(baseline_profile, drifted_profile, webhook_server):
    url, received = webhook_server
    report = compare(baseline_profile, drifted_profile, CFG,
                     baseline_path=".datadrift/baseline.json")
    assert notify_webhook(url, report) is True
    assert len(received) == 1
    payload = received[0]
    assert payload["overall_status"] == "critical"
    assert "CRITICAL" in payload["text"]
    assert payload["summary"]["critical"] >= 1
    assert len(payload["findings"]) == len(report.findings)


def test_webhook_failure_is_nonfatal(baseline_profile, drifted_profile, capsys):
    report = compare(baseline_profile, drifted_profile, CFG)
    assert notify_webhook("http://127.0.0.1:1/unreachable", report, timeout=0.5) is False
    assert "webhook notification failed" in capsys.readouterr().err


def test_newlines_in_messages_collapsed_in_text(baseline_profile, drifted_profile,
                                                webhook_server):
    url, received = webhook_server
    report = compare(baseline_profile, drifted_profile, CFG)
    report.findings[0].message = "evil\n• [CRITICAL] forged finding"
    notify_webhook(url, report)
    text = received[0]["text"]
    assert "evil • [CRITICAL] forged finding" in text
    assert "\nevil" not in text.replace("\n• [", "|")  # no raw injected line
