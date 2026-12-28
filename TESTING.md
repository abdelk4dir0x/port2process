# Testing guide (local, no malware)

All tests use real OS socket APIs and benign local sockets. Nothing here is
malicious or malware-like.

## 1. Automated suite

From `G:\cybersecuritytools\port2process`:

```powershell
$env:PYTHONUTF8 = '1'
py -m pytest tests -q
```

Or run tests plus a headless app smoke test:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\run_ui_tests.ps1
```

What is covered:

| Area | Test |
|---|---|
| TCP/UDP enumeration, states, IPv4/IPv6 | `tests/test_core.py`, `tests/test_tree_permissions.py` |
| Process attribution (PID, exe, user, start) | `tests/test_core.py::test_real_socket_enumeration_and_attribution` |
| Multiple sockets on one port | `tests/test_core.py::test_multiple_processes_on_one_port_are_separate_entries` |
| IPv4 + IPv6 on one port merge into one entry | `tests/test_core.py::test_ipv4_and_ipv6_on_same_port_merge_into_one_entry` |
| Process tree (parent / child / sub-process) | `tests/test_tree_permissions.py::test_descendants_only_follow_real_parent_child_data` |
| PID reuse | `tests/test_tree_permissions.py::test_pid_reuse_creates_a_new_instance`, `tests/test_core.py::test_history_persistence_and_pid_reuse` |
| Process exits mid-inspection | `tests/test_tree_permissions.py::test_process_dies_mid_enumeration_is_handled` |
| Permission failures | `tests/test_tree_permissions.py::test_access_denied_is_recorded_not_guessed`, `test_socket_table_denial_returns_explicit_status` |
| SQLite persistence / history | `tests/test_core.py::test_history_persistence_and_pid_reuse` |
| Filtering, grouping, sorting, back navigation | `tests/test_ui.py` |
| Filtered cards survive repeated live refreshes | `tests/test_ui.py::test_filtered_cards_survive_repeated_refreshes` |
| Scroll position anchored when sockets appear | `tests/test_ui.py::test_live_add_does_not_jump_scroll_to_top` |
| Port summary strip lists all ports and navigates on click | `tests/test_ui.py::test_port_summary_strip_lists_ports_and_emits_click` |
| Connections / History tables scroll | `tests/test_ui.py::test_live_tables_are_scrollable` |
| Single-instance guard | `tests/test_ui.py::test_single_instance_guard` |
| Exports (CSV/JSON/HTML) | `tests/test_export.py` |
| Facts-only vocabulary (no verdict words) | `tests/test_core.py::test_availability_vocabulary`, `tests/test_export.py::test_html_is_clean_and_has_no_verdict_words` |

### Which tests are in this repository

Only the project's own automated suite is published here — the five files in
`tests/` (`conftest.py`, `test_core.py`, `test_tree_permissions.py`,
`test_export.py`, `test_ui.py`), totalling **25 tests**, plus the headless app
smoke test in `tools\run_ui_tests.ps1`. Those are the tests run by GitHub CI.

**External / private tests are intentionally not uploaded.** Additional tests
you keep locally (for example, your own socket, permission, persistence, or
stress scenarios) are mentioned here for local verification only and are not
part of the published repository or CI. Keep them in a gitignored folder such
as `local-tests\` or `external-tests\` so they are never committed by accident;
both names are already ignored in `.gitignore`.

## 2. Manual socket verification

Run the benign local test server in one terminal:

```powershell
py tools\local_test_server.py
```

It prints a TCP listening port and a UDP port. In another terminal:

```powershell
py main.py
```

Check that:

- The TCP port appears as a **listening** card owned by `python.exe` with the
  correct PID, path, and user.
- The established client connections appear under **Network connections**
  with state `ESTABLISHED` / `TIME_WAIT`, separate from the listening socket.
- The UDP port appears with no state shown (UDP has no connection state).
- Opening the card shows the process tree, executable metadata, hash, and
  signature result loaded in the background.

## 3. Permission / admin behaviour

Run once normally and once from an elevated terminal:

```powershell
Start-Process py -ArgumentList 'main.py' -Verb RunAs
```

Without admin, a calm notice appears in the sidebar. Some paths, command
lines, and users legitimately show `Access denied`. This is recorded, never
guessed.

## 4. Signatures and hashing

```powershell
py -c "from p2p.core.signature import winverifytrust; print(winverifytrust(r'C:\Windows\System32\notepad.exe'))"
py -c "from p2p.core.signature import sha256_file; print(sha256_file(r'C:\Windows\System32\notepad.exe')[1])"
```

`winverifytrust` uses `WTD_UI_NONE`, so it never displays a Windows dialog.
Results are factual WinVerifyTrust return codes; catalog-signed files can
report `No embedded signature detected`.

## 5. Database inspection

```powershell
$db = "$env:APPDATA\port2process\history.sqlite3"
py -c "import sqlite3; c=sqlite3.connect(r'$db'); print(c.execute('select count(*) from events').fetchone())"
```

Identity is always `PID + create_time_us`; a reused PID creates a new row.

## 6. Known limits (by design)

- A ~2 second refresh can miss very short-lived connections.
- History only covers periods while port2process was running.
- Per-port byte counters are not available from the APIs used and are shown
  as `Not available`.
- `Unavailable` is never a conclusion about a file or process.
