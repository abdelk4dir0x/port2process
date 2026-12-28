"""Facts-only exports in CSV, JSON and HTML."""

from __future__ import annotations

import json

from p2p.core.availability import NOT_AVAILABLE
from p2p.core.export import to_csv, to_html, to_json, write_export
from p2p.core.models import Connection, PortEntry, ProcessSnapshot


def _payload():
    proc = ProcessSnapshot(pid=4242, create_time_us=111_000_000, name="sample.exe",
                           exe=r"C:\apps\sample.exe", username="user")
    conn = Connection("TCP", "127.0.0.1", 8080, "10.0.0.9", 443, "ESTABLISHED", 4242, 111_000_000, "IPv4")
    entry = PortEntry("TCP", "127.0.0.1", 8080, 4242, 111_000_000, proc, [conn])
    entry.sha256 = "a" * 64
    entry.signature_result = "Signature verified"
    entry.signature_status = "Available"
    return {"kind": "port", "entry": entry, "process": proc, "snapshot": None}


def test_json_is_factual_and_marked():
    data = json.loads(to_json(_payload()))
    assert data["app"] == "port2process"
    assert data["port"]["local_port"] == 8080
    assert data["port"]["sha256"] == "a" * 64
    assert "monitoring periods only" in data["note"]


def test_csv_contains_unavailable_marker():
    text = to_csv(_payload())
    assert "field,value" in text
    assert "127.0.0.1" in text
    assert NOT_AVAILABLE in text or "Not available" in text


def test_html_is_clean_and_has_no_verdict_words():
    text = to_html(_payload()).lower()
    assert "#fff" in text
    assert "port details" not in text  # no invented section
    for verdict in ("suspicious", "malicious", "safe", "threat", "risk score"):
        assert verdict not in text


def test_write_export_all_formats(tmp_path):
    for suffix in (".json", ".csv", ".html"):
        target = tmp_path / f"report{suffix}"
        assert write_export(_payload(), target) == str(target)
        assert target.stat().st_size > 100
