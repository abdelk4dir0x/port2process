# Privacy

`port2process` is designed to be used on machines where privacy matters.

## What it does

- Reads the local OS socket tables via `psutil`.
- Reads local process metadata via Windows APIs.
- Computes SHA-256 and calls WinVerifyTrust for executables that own ports.
- Stores observation timestamps in a local SQLite database.
- Reads and writes a small local JSON settings file.

## What it does not do

- No network connections of any kind.
- No telemetry, analytics, crash reporting, or update checks.
- No cloud storage, sync, or external resource loading.
- No services, drivers, scheduled tasks, registry startup entries, or other
  persistence mechanisms.
- No modification of the processes, files, or connections it inspects.
- No malware detection, scoring, or judgment about files or processes.

## Local data

| Data | Location | Contents |
|---|---|---|
| History | `%APPDATA%\port2process\history.sqlite3` | Process, port, connection observations with first/last seen and event notes |
| Settings | `%APPDATA%\port2process\settings.json` | Refresh interval, export folder, UI preferences |

You can delete either file at any time. The app will recreate defaults on the
next launch. **History → Clear history** removes observations without closing
the app.

## Exports

CSV, JSON, and HTML reports are written only where you choose. They contain
the same facts the UI shows and are never uploaded.

## Fonts and assets

All fonts, icons, and the logo are bundled locally. Nothing is downloaded at
runtime.

## Elevated mode

"Restart as admin" invokes the standard Windows `runas` prompt. Elevated mode
is optional and only reveals information Windows allows. It does not change
the privacy model.
