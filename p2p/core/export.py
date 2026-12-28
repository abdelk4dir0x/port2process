"""CSV / JSON / HTML exports. Facts only; unavailable data is labeled."""

from __future__ import annotations

import csv
import html
import io
import json
import os
import time
from pathlib import Path
from typing import Any

from .availability import NOT_AVAILABLE, format_timestamp
from .models import PortEntry, ProcessSnapshot, Snapshot


def _clean(value: Any) -> Any:
    if value is None or value == "":
        return NOT_AVAILABLE
    if isinstance(value, (list, tuple)):
        return ", ".join(str(_clean(v)) for v in value)
    return value


def _entry_dict(entry: PortEntry) -> dict[str, Any]:
    proc = entry.process
    return {
        "observed_at": format_timestamp(entry.last_seen),
        "protocol": entry.protocol,
        "local_ip": entry.local_ip,
        "local_ips": entry.addresses,
        "local_port": entry.local_port,
        "state": entry.state,
        "owning_pid": entry.pid if entry.pid is not None else NOT_AVAILABLE,
        "process": proc.display_name if proc else NOT_AVAILABLE,
        "executable_path": proc.exe if (proc and proc.exe) else (proc.exe_status if proc else NOT_AVAILABLE),
        "user": proc.username if (proc and proc.username) else (proc.user_status if proc else NOT_AVAILABLE),
        "parent_pid": proc.parent_pid if (proc and proc.parent_pid is not None) else NOT_AVAILABLE,
        "sha256": entry.sha256 or entry.hash_status,
        "signature": entry.signature_result,
        "signature_status": entry.signature_status,
        "first_seen": format_timestamp(entry.first_seen),
        "last_seen": format_timestamp(entry.last_seen),
        "connections": [c.as_dict() for c in entry.connections],
    }


def _process_dict(proc: ProcessSnapshot) -> dict[str, Any]:
    return {
        "pid": proc.pid,
        "create_time_us": proc.create_time_us if proc.create_time_us > 0 else NOT_AVAILABLE,
        "name": proc.name,
        "executable_path": proc.exe or proc.exe_status,
        "command_line": proc.command_line,
        "user": proc.username or proc.user_status,
        "parent_pid": proc.parent_pid if proc.parent_pid is not None else proc.parent_status,
    }


def payload_dict(payload: dict[str, Any]) -> dict[str, Any]:
    entry = payload.get("entry")
    proc = payload.get("process")
    snapshot = payload.get("snapshot")
    return {
        "app": "port2process",
        "generated_at": format_timestamp(time.time()),
        "note": "History covers monitoring periods only; a ~2s refresh can miss short-lived connections.",
        "kind": payload.get("kind", "port"),
        "port": _entry_dict(entry) if isinstance(entry, PortEntry) else None,
        "process": _process_dict(proc) if isinstance(proc, ProcessSnapshot) else None,
        "observation_time": format_timestamp(snapshot.timestamp) if isinstance(snapshot, Snapshot) else NOT_AVAILABLE,
    }


def to_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload_dict(payload), indent=2, ensure_ascii=False, default=str)


def to_csv(payload: dict[str, Any]) -> str:
    data = payload_dict(payload)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["field", "value"])
    for key, value in data.items():
        if key in ("port", "process"):
            continue
        writer.writerow([key, _clean(value)])
    if data.get("port"):
        writer.writerow([])
        writer.writerow(["port field", "value"])
        for key, value in data["port"].items():
            if key != "connections":
                writer.writerow([key, _clean(value)])
        writer.writerow([])
        writer.writerow(["remote_ip", "remote_port", "state", "pid"])
        for conn in data["port"]["connections"]:
            writer.writerow([_clean(conn.get("remote_ip")), _clean(conn.get("remote_port")),
                             _clean(conn.get("state")), _clean(conn.get("pid"))])
    if data.get("process"):
        writer.writerow([])
        writer.writerow(["process field", "value"])
        for key, value in data["process"].items():
            writer.writerow([key, _clean(value)])
    return stream.getvalue()


def to_html(payload: dict[str, Any]) -> str:
    data = payload_dict(payload)
    rows: list[str] = []

    def section(title: str, values: dict[str, Any]) -> None:
        rows.append(f"<h2>{html.escape(title)}</h2>")
        rows.append("<table>")
        for key, value in values.items():
            if key == "connections":
                continue
            rows.append(
                f"<tr><th>{html.escape(str(key))}</th><td>{html.escape(str(_clean(value)))}</td></tr>"
            )
        rows.append("</table>")

    if data.get("port"):
        section("Port", data["port"])
        connections = data["port"]["connections"]
        rows.append("<h2>Sockets on this port</h2><table><tr><th>Remote IP</th><th>Remote port</th><th>State</th><th>PID</th></tr>")
        for conn in connections:
            rows.append(
                "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                    html.escape(str(_clean(conn.get("remote_ip")))),
                    html.escape(str(_clean(conn.get("remote_port")))),
                    html.escape(str(_clean(conn.get("state")))),
                    html.escape(str(_clean(conn.get("pid")))),
                )
            )
        rows.append("</table>")
    if data.get("process"):
        section("Process", data["process"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>port2process export</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#fff;color:#141418;
font-family:Inter,Segoe UI,sans-serif;padding:56px;max-width:1000px;margin:auto}}
h1{{font-size:32px;margin:0 0 6px;font-weight:800}}
p.intro{{color:#71717a;font-size:13px;margin:0 0 40px}}
h2{{font-size:15px;margin:34px 0 12px;font-weight:700}}
table{{width:100%;border-collapse:collapse;font-size:12px}}
th,td{{text-align:left;padding:8px 10px;vertical-align:top}}
th{{width:210px;color:#71717a;font-weight:600}}
tr:nth-child(even){{background:#fafafc}}
.note{{margin-top:44px;color:#a1a1aa;font-size:11px}}
</style></head><body>
<h1>port2process</h1>
<p class="intro">Exported {html.escape(data['generated_at'])} · observation {html.escape(data['observation_time'])}</p>
{''.join(rows)}
<p class="note">{html.escape(data['note'])}</p>
</body></html>"""


def write_export(payload: dict[str, Any], path: os.PathLike | str) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix.lower()
    if suffix == ".json":
        target.write_text(to_json(payload), encoding="utf-8")
    elif suffix == ".csv":
        target.write_text(to_csv(payload), encoding="utf-8-sig", newline="")
    else:
        target.write_text(to_html(payload), encoding="utf-8")
    return str(target)


def export_interactive(payload: dict[str, Any], settings, history=None, parent=None) -> str | None:
    """Open a save dialog and write the chosen format. UI-facing helper."""
    from PySide6.QtWidgets import QFileDialog

    folder = settings.get("export_folder", "") or str(Path.home() / "Documents")
    name = f"port2process-{time.strftime('%Y%m%d-%H%M%S')}.html"
    path, _ = QFileDialog.getSaveFileName(
        parent, "Export investigation", os.path.join(folder, name),
        "HTML report (*.html);;JSON (*.json);;CSV (*.csv)",
    )
    if not path:
        return None
    return write_export(payload, path)
