# Architecture

## Goals

- Reliable socket-to-process attribution on Windows.
- Facts-only presentation with no verdicts.
- Responsive UI under continuous 2-second refreshes.
- Offline-first, no services, no persistence mechanisms.

## Layering

```
main.py
  └─ p2p/app.py                 QApplication, single-instance guard, splash, startup
       └─ p2p/ui/                PySide6 shell, pages, widgets, theme
            └─ p2p/core/         data collection, storage, export (no UI imports)
```

### Core modules

| Module | Responsibility |
|---|---|
| `models.py` | Typed observations: `Connection`, `PortEntry`, `ProcessSnapshot`, `Snapshot`. |
| `availability.py` | Fixed status vocabulary and formatting helpers. No verdict words. |
| `enumeration.py` | Reads socket tables, builds process map, groups entries, links history. |
| `process` data lives in `models.py`; helpers in `enumeration.py` build ancestry and descendants. |
| `filemeta.py` | File size and PE version metadata. |
| `signature.py` | Streaming SHA-256 and WinVerifyTrust via ctypes, `WTD_UI_NONE`. |
| `verification.py` | Background `QThread`, cache by path + size + modified time, throttling. |
| `history.py` | SQLite store with first/last seen and event log. |
| `monitor.py` | `StartupWorker` (real splash steps) and `Monitor` (interval refresh). |
| `settings.py` | JSON settings under `%APPDATA%`. |
| `export.py` | CSV, JSON, and HTML report generation. |

### UI modules

| Module | Responsibility |
|---|---|
| `theme.py` | White/bold palette, bundled Inter fonts, global stylesheet. |
| `icons.py` | Inline SVG icons rendered with `QSvgRenderer`. |
| `splash.py` | Real-step splash with thin progress line. |
| `main_window.py` | Full-screen shell, sidebar, breadcrumbs, navigation, monitor wiring. |
| `widgets.py` / `widgets_table.py` / `widgets_tree.py` | Pills, search, empty states, borderless tables, soft process tree. |
| `pages/` | Open ports, port investigation, connections, process explorer, history, settings. |

## Threading model

| Thread | Work |
|---|---|
| Main (Qt) | UI, user input, applying snapshots (only the visible page), minor SQLite lookups. |
| `StartupWorker` | Open history, first full enumeration, start session. Low priority. |
| `Monitor` | Periodic enumeration + history recording, then emits a snapshot. Low priority. |
| `VerificationWorker` | SHA-256 and WinVerifyTrust, cached and throttled. Low priority. |

Qt signals carry snapshots and verification results to the main thread. Workers
never touch widgets. Cleanup is idempotent via `MainWindow.shutdown()` wired to
both `closeEvent` and `aboutToQuit`.

## Data flow

1. `enumerate_connections()` reads TCP/UDP sockets for IPv4 and IPv6.
2. `ProcessInfoProvider` builds process snapshots for all live PIDs, keyed by
   `(pid, create_time_us)`; PID reuse invalidates the cache.
3. Connections are linked to their owning process instance.
4. Grouping key is `(protocol, local_port, pid, create_time_us)`. All local
   addresses for that key are merged into one `PortEntry`.
5. History first/last seen are attached using a stable key: protocol, joined
   sorted addresses, port, PID, creation time.
6. The snapshot is handed to the UI. Only the active page is updated; hidden
   pages are marked dirty and catch up on navigation.

## Identity rules

- Process: `(pid, create_time_us)` — never PID alone.
- Port entry: `(protocol, port, pid, create_time_us)`.
- Connection: protocol, local address/port, remote address/port, state, owning
  process instance.

These rules make PID reuse and duplicate IPv4/IPv6 sockets safe and keep the
UI from showing the same service twice.

## Performance decisions

- No per-card `QGraphicsEffect`; 100+ effects corrupted rendering and cost
  frame time. Elevation comes from spacing and a faint edge.
- Layouts are rebuilt only when the visible set/order actually changes
  (signature check). Otherwise labels are compared before being set.
- Scroll position is preserved with an anchor item across live changes.
- Hidden pages do no work on refresh.
- Hidden Qt pages are not updated until shown.
- Cached file icons, pixmaps, and formatted timestamps.
- Verification is throttled and skips files larger than 200 MB.

## SQLite schema (v1)

| Table | Key | Purpose |
|---|---|---|
| `processes` | `pid, create_time_us` | Process observations with first/last seen |
| `ports` | `protocol, local_ip, local_port, pid, create_time_us` | Port observations; `local_ip` holds the joined address list |
| `connections` | protocol, local/remote endpoints, state, process instance | Connection observations |
| `events` | autoincrement id | `first_seen`, `last_seen`, monitor start/stop notes |
| `meta` | key | Schema version |

History stores changes (first/last seen), not a full snapshot per refresh.

## Build

`p2p.spec` builds a PyInstaller **onedir** bundle (fast startup, no extraction
delay), with bundled fonts, logo, and icon, no console, and no UPX.
