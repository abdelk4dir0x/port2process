# Frequently asked questions

## Is this an antivirus or malware scanner?

No. It reports facts from the operating system and Windows verification APIs.
It does not scan for malware, assign scores, or label anything as safe,
suspicious, or malicious.

## Why does a process show `Access denied`?

Windows protects some system and protected processes. Without elevated
privileges, their command line, user, path, or parent may be unreadable. Use
the sidebar's **Restart as admin** option, or run the app from an elevated
terminal. Some values remain protected even as admin.

## Why do I see both `0.0.0.0` and `::` for the same program?

The service is listening on both IPv4 and IPv6. `port2process` merges them into
a single card and lists both addresses so it is clear that it is one service.

## Why did two processes with the same port appear as two cards?

Two different process instances really do own sockets on that port. Each card
shows its own PID and executable so you can tell them apart.

## Why is a connection shown with no remote address?

Listening sockets and many UDP sockets have no remote endpoint. The app shows
`Not available` for that field rather than inventing one.

## Why does signature say `No embedded signature detected`?

That is the literal result returned by `WinVerifyTrust` for a PE file's
embedded signature. Windows system files are often catalog-signed, so they can
report no embedded signature while still being validly signed via a catalog.
It is a factual result, not a verdict.

## Why is SHA-256 `Not checked`?

Hashing and verification run in the background so the UI stays responsive.
Very large files (over 200 MB) are deliberately left as `Not checked` to avoid
heavy disk use. You can still export the investigation; the status is recorded
honestly.

## Does history include everything that ever happened?

No. History starts when the app starts and ends when it closes. It records
first/last seen and events for observations it actually made. A ~2 second
refresh can miss very short-lived connections, and nothing is known about
periods when the app was closed.

## Why use PID + creation time instead of just PID?

Windows can reuse a PID after a process exits. Storing the creation time as
part of the identity prevents two different processes that shared a PID from
being merged into one history record.

## Does the app send data anywhere?

No. There is no network code, telemetry, update check, or cloud service. See
[PRIVACY.md](PRIVACY.md).

## Why did a second launch not open a new window?

`port2process` uses a single-instance guard. A later launch focuses the
already-running window instead of creating a second copy with its own monitor
and background workers.

## Why does Windows warn about the downloaded file?

Community builds are not code-signed with a paid certificate, so SmartScreen
can warn. If you trust the source, run `tools\unblock.ps1` once. Always verify
you downloaded from the official repository.

## Can I use it on Linux or macOS?

No. It relies on Windows socket and process APIs and PySide6. Windows 10/11 is
supported.

## The UI feels wrong or empty after an update

Try `Refresh` in the top bar. If a page looks stuck, navigate to another page
and back. You can also restart the app; history is stored separately and will
still be there.
