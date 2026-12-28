# Changelog

All notable changes to this project are documented here. This project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-12-09

First public release.

### Added

- **Open ports** landing page with per-port cards, quick port strip, grouping,
  search, filters, and visible sort pills.
- **Port investigation** page: port details, sockets, executable metadata,
  SHA-256, WinVerifyTrust result, process tree, other network activity, and
  observation history.
- **Network connections** and **Process explorer** pages with navigation
  between ports and processes.
- **History** browser backed by SQLite with first/last seen and events.
- **Settings** for refresh interval, export folder, and About.
- CSV, JSON, and HTML exports.
- Full-screen shell with hover window controls, F11/Esc handling, and a
  real-step splash screen.
- Bundled Inter font, logo, and generated `.ico`.
- Offline single-instance guard, low-priority background workers, verification
  throttling, and a 200 MB verification size cap.
- 25 automated tests, headless UI smoke test, PyInstaller onedir build.

### Design decisions

- Facts-only vocabulary with no scores, verdicts, or security labels.
- Process identity is PID + creation time, never PID alone.
- IPv4 and IPv6 sockets for one process and port are merged into one entry.
- Scroll position and expansion state are preserved across live refreshes.

[1.0.0]: https://github.com/abdelk4dir0x/port2process/releases/tag/v1.0.0
