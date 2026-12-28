# Contributing

Thanks for helping improve `port2process`. This project is intentionally
investigation-first and facts-only; please read the ground rules before opening
a pull request.

## Ground rules

- **No verdicts.** Do not add scores, risk levels, threat labels, gauges, or
  words like "safe", "suspicious", or "malicious" to the UI or reports.
- **No guessing.** If a value is not available from a real source, display one
  of the fixed statuses: `Available`, `Not available`, `Access denied`,
  `Not checked`, `Verification failed`.
- **No network calls.** The app is fully offline-first. Do not add telemetry,
  update checks, cloud lookups, or external resource loading.
- **Identity is PID + creation time.** Never key processes by PID alone.
- **Respect the UI language.** Keep the white, bold, airy design: no heavy
  borders, grid lines, gauges, decorative charts, or alert colors.
- **Keep private tests local.** Only the project's own suite in `tests/` is
  published. Do not commit external or private test files; use a gitignored
  folder such as `local-tests\` instead. See [TESTING.md](TESTING.md).

## Development setup

Windows 10/11 and Python 3.11+ are required.

```powershell
git clone https://github.com/abdelk4dir0x/port2process.git
cd port2process
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
py main.py
```

Run the tests before opening a PR:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\run_ui_tests.ps1
```

That runs the pytest suite and a headless full-app smoke test. To run only the
unit tests:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
py -m pytest tests -q
```

## Project layout

| Path | Purpose |
|---|---|
| `p2p/core/` | Enumeration, models, history, monitoring, settings, export, signature. No UI imports. |
| `p2p/ui/` | Theme, icons, splash, shell, widgets, pages. |
| `assets/` | Logo, `.ico`, bundled Inter font files. |
| `tests/` | pytest suite (headless Qt where needed). |
| `tools/` | Local test server, screenshot and benchmark helpers, unblock script. |
| `docs/` | User, architecture, privacy, and release documentation. |

## Code style

- Python 3.11+ syntax, `from __future__ import annotations` in new modules.
- Prefer small, typed functions and dataclasses.
- Keep the `core` package free of Qt imports where practical.
- Run heavy work in worker threads; never block the UI thread.
- Preserve scroll position and expansion state on live refreshes.

## Pull requests

1. Fork the repository and create a topic branch from `main`.
2. Make a focused change with a clear commit message.
3. Add or update tests for behavior changes.
4. Run `tools\run_ui_tests.ps1` and paste the result in the PR.
5. Fill in the pull request template and link any related issue.

## Reporting bugs

Use the bug report template and include your Windows version, Python version
(or packaged build), steps to reproduce, and what you expected versus what you
observed. If a value showed `Access denied` or `Not available`, include that
exact text — it is useful diagnostic information, not an error.

## Security issues

Do **not** open a public issue for a vulnerability. Follow
[SECURITY.md](SECURITY.md).
