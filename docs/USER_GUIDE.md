# User guide

This guide is written for someone who has never used a tool like this. No
networking knowledge is required.

## Start the app

Run `port2process.exe` from the unzipped release, or `py main.py` from source.
The splash screen shows real startup steps ("Opening history…", "Reading
ports…", "Starting monitor…") and then fades into the **Open ports** page.

The app opens full screen. Move the mouse to the top edge to reveal the
window controls. `F11` toggles full screen and `Esc` leaves it.

If you see a small notice saying the view is limited, you are not running as
administrator. Some paths, command lines, and users will show `Access denied`.
The **Restart as admin** button asks Windows for elevation; nothing is elevated
without your consent.

## Page 1: Open ports

This is the default page. Each card tells the story of one open port.

**The card header** shows the port number, protocol (TCP or UDP), local
address, and state for TCP. UDP has no connection state, so none is shown.
If a service listens on both IPv4 and IPv6, you will see both addresses and an
`IPv4 + IPv6` badge — it is one service, not two.

**Who owns it** shows the app icon, executable name, PID, full path, and the
user it runs as.

**Process context** shows the parent process, number of child processes, start
time, and how long it has been running.

**What is happening on this port** gives short factual lines: counts of
listening sockets and established connections, connections waiting to close,
unique remote addresses, other ports the same process uses, per-port byte
counts (normally `Not available`), and first/last seen by port2process.

**Signature and hash** are loaded in the background. Until then they show
`Not checked`.

### Finding a port quickly

The strip near the top lists every open port as a chip, for example
`443 · TCP`. Use the ‹ › buttons to scroll through all of them. Click a chip to
jump straight to that card; it is highlighted briefly so you can spot it.

### Grouping, filtering, and sorting

- **Group** switches between one card per port and one card per process.
- **Sort** changes the order: Port, Process, Connections, or Protocol. The
  selected pill turns black.
- The protocol and state pills filter the list. `All` is selected by default.
- The process dropdown filters to one process instance.
- The search field matches port numbers, addresses, protocol, exe name, path,
  PID, and user.

Live monitoring never clears your filters or moves your scroll position. New
sockets are added in place.

### TCP states are kept separate

`Listening`, `Established`, and other TCP states are never mixed up. A
listening socket is a service waiting for connections; an established
connection is an active conversation. Both may exist on the same port and are
counted separately on the card.

## Page 2: Port investigation

Click any port card to open its full investigation. Sections are separated by
space, not lines:

- **A · Port details** — addresses, port, protocol, state, PID, process start,
  observation time, and every socket currently on the port.
- **B · The executable and its process** — name, full path, size, version,
  publisher, description, command line, user, creation time, parent PID,
  SHA-256, and the literal WinVerifyTrust result.
- **C · Process tree** — ancestors, the selected process, and all descendants
  with real parent/child relationships. Each row shows its relation:
  Ancestor, Selected, Child, or Descendant. Expand/collapse branches or use
  Expand all / Collapse all. Selecting a row shows that process's details.
- **D · Other network activity** — every other socket owned by the process and
  its sub-processes.
- **E · History** — first/last seen, explicitly labeled as monitoring periods
  only.

Quick actions at the top: Open file location, Copy path, Copy hash, Export.

**Back** returns you to the Open ports page with your previous filters and
scroll position intact.

## Page 3: Network connections

One row per socket the OS reported. Use the search field and protocol/state
pills to narrow it down. Double-click a row to investigate its process.

First/last seen here are stored observations, not a full traffic log.

## Page 4: Process explorer

A live tree of all processes with socket counts, listening ports, user, path,
and creation time. Use the pills to show only processes with sockets or only
those listening. Search works across name, PID, path, and user. Double-click a
process (or press **Investigate selected**) to open its investigation.

## Page 5: History

Browse stored observations by Ports, Connections, Processes, or Events.
History only covers periods while port2process was running. **Clear history**
removes stored observations; monitoring itself continues.

## Page 6: Settings

- **Refresh interval** — how often the OS socket table is read. Default 2 s.
- **Export folder** — default location for reports.
- **About** — version, data paths, and an honest description of what the app
  is and is not.

## Understanding the status words

| Status | Meaning |
|---|---|
| `Available` | A real value was read from a data source. |
| `Not available` | The OS or file did not provide this value. |
| `Access denied` | The OS refused access, usually due to permissions. |
| `Not checked` | No check has been run yet (for example, background hashing is still pending). |
| `Verification failed` | A verification was attempted and returned an error. |
| `No embedded signature detected` | Literal WinVerifyTrust result for a PE file's embedded signature. Not a judgment. |

None of these mean "safe" or "unsafe". They describe whether information was
obtained, nothing more.

## Keyboard and windows

- `F11` — toggle full screen
- `Esc` — leave full screen
- Window controls — hover near the top edge

## Getting help

See [FAQ.md](FAQ.md) and [TESTING.md](../TESTING.md). When reporting an issue,
include the exact status text you saw — it is useful diagnostic information.
