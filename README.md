<p align="center">
  <img src="assets/logo.png" alt="port2process logo" width="112">
</p>

<h1 align="center">port2process</h1>

<p align="center">
  <strong>Open ports, clearly explained.</strong><br>
  A premium, offline-first Windows app that shows which ports are open, which executable and process owns each one, and what is happening on it right now.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows-0078D6" alt="Windows">
  <img src="https://img.shields.io/badge/tests-25%20passing-brightgreen" alt="25 tests passing">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license">
  <img src="https://img.shields.io/badge/offline--first-yes-informational" alt="Offline-first">
  <img src="https://img.shields.io/badge/telemetry-none-green" alt="No telemetry">
</p>

## Screenshots

| Open ports | Port investigation |
|---|---|
| ![Open ports page](docs/screenshots/open-ports.png) | ![Port investigation page](docs/screenshots/port-investigation.png) |

_Screenshots use synthetic demonstration data, not real host information._

---

## What it is

`port2process` is an **investigation and visibility tool** for Windows. It answers:

- Which TCP and UDP ports are open?
- Which executable and process owns each port, and why is that process running?
- What is happening on each port right now?
- What are the process's parent, children, and sub-processes?
- What else does that process listen on or connect to?
- What changed while `port2process` was monitoring?

It is **not** an antivirus, malware detector, threat-scoring tool, or "security checker". It makes no judgments about files or processes.

**Facts only:** every displayed value comes from a real data source (OS socket tables, process APIs, WinVerifyTrust, SHA-256, SQLite). If a value cannot be obtained, the app shows one of: `Available`, `Not available`, `Access denied`, `Not checked`, `Verification failed`. "Unavailable" is never a conclusion about a file or process. There are no verdict words, scores, gauges, or alerts.

## Quick start (Windows)

Requirements: **Windows 10/11**, **Python 3.11+**.

**From source — one command:**

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

It checks Python, installs dependencies if needed, and starts the app.

**Manual setup:**

```powershell
git clone https://github.com/abdelk4dir0x/port2process.git
cd port2process
py -m pip install -r requirements.txt
py main.py
```

Prebuilt releases (when published): **[github.com/abdelk4dir0x/port2process/releases](../../releases)** — unzip and run `port2process.exe`. No Python required.

If Windows SmartScreen blocks a downloaded copy, unblock the files first:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\unblock.ps1
```

Running as administrator reveals more detail (command lines, users, paths). Without admin, a calm notice offers **Restart as admin**.

The app opens full screen. `F11` toggles full screen, `Esc` leaves it, and window controls appear when you hover near the top edge.

## What you get

| Page | What it shows |
|---|---|
| **Open ports** (default) | Airy cards for every open port: owner, PID, exe path, user, parent, children, start time, connection counts, remote addresses, states, first/last seen, signature and hash. A scrollable strip at the top lists every port for instant navigation. Group by port or process; search, filter, sort. |
| **Port investigation** | Port details and every socket on it, executable metadata (size, version, publisher, command line), SHA-256 and WinVerifyTrust result, full process tree with relationships, other network activity, and observation history. |
| **Network connections** | Every reported socket with process, PID, local/remote address, state, and first/last seen. Click a row to investigate its process. |
| **Process explorer** | Live process tree from real parent/child data with socket counts, listening ports, path, user, and creation time. |
| **History** | SQLite-backed observations and events from monitoring sessions only. |
| **Settings** | Refresh interval (default 2 s), export folder, About. |

Additional details:

- TCP listening, established TCP, other TCP states, and UDP are kept distinct — a listening port is never shown as an outbound connection.
- One service listening on both IPv4 and IPv6 appears as **one** entry with all addresses shown, not two unrelated apps.
- Several processes sharing one port appear as separate entries with their own PIDs.
- CSV, JSON, and clean white HTML exports are available from an investigation.
- Monitoring starts on launch and stops on close. No services, drivers, or persistence mechanisms.

## How it works

Data sources are all local and real:

- **Sockets and owners:** `psutil.net_connections()` backed by the Windows socket tables.
- **Process identity:** PID **plus** creation time, so PID reuse cannot merge two different processes.
- **Process metadata:** Windows process APIs via `psutil` and `pywin32`; PE version resources via `win32api`.
- **Hash and signature:** streaming SHA-256 and `WinVerifyTrust` with `WTD_UI_NONE`, in a background worker, cached by path + size + modified time. Files over 200 MB are left as `Not checked`.
- **History:** SQLite (`%APPDATA%\port2process\history.sqlite3`) storing first/last seen changes and events, not periodic full snapshots.

Everything is offline-first. There is no network access, telemetry, or cloud sync.

## Important limitations

- A ~2 s refresh can miss very short-lived connections.
- History only covers periods while `port2process` was running. It cannot reconstruct anything from before or after.
- Per-port byte counters are not provided by the APIs used and are shown as `Not available`.
- Protected/system processes can legitimately report `Access denied` for paths, command lines, or users.
- `No embedded signature detected` is a literal WinVerifyTrust result for a PE file; catalog-signed files can report this. It is not a judgment.

## Documentation

- [User guide](docs/USER_GUIDE.md) — beginner walkthrough and status glossary
- [FAQ](docs/FAQ.md) — common questions and troubleshooting
- [Architecture](docs/ARCHITECTURE.md) — modules, threading model, data flow, schema
- [Privacy](docs/PRIVACY.md) — what is stored locally and what is never collected
- [Testing guide](TESTING.md) — automated tests and a benign local socket test server
- [Contributing](CONTRIBUTING.md) — development setup and pull request process
- [Releasing](docs/RELEASING.md) — build and GitHub release checklist
- [Changelog](CHANGELOG.md) — version history

## Development

```powershell
# Install dependencies (including pytest for tests)
py -m pip install -r requirements-dev.txt

# Run the app from source
py main.py

# Run all automated tests + headless UI smoke test
powershell -ExecutionPolicy Bypass -File .\tools\run_ui_tests.ps1

# Build a distributable (PyInstaller onedir)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Output: `dist\port2process-v1.0.0.zip` with bundled fonts, logo, and icon. The packaged app needs no Python installation.

## Repository metadata (for maintainers)

Suggested GitHub description:

> Offline-first Windows app for investigating open ports, TCP/UDP connections, and the processes that own them. Facts only.

Suggested topics:

`windows` `python` `pyside6` `networking` `ports` `netstat` `process-explorer` `sysadmin` `sqlite` `offline-first` `forensics` `cybersecurity`

## License

[MIT](LICENSE) — see also [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
