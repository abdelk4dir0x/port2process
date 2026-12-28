# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 1.0.x | Yes |
| < 1.0 | No |

## Reporting a vulnerability

Please report potential vulnerabilities privately using GitHub's
**Security → Report a vulnerability** feature on the repository, or by
contacting the maintainers directly. Do not open a public issue.

Include:

- affected version and platform,
- steps to reproduce,
- impact and any suggested fix,
- whether the issue requires administrator privileges.

You should receive an acknowledgement within 7 days. Please allow time for a
fix before public disclosure.

## Scope notes

`port2process` is a read-only visibility tool. It:

- does not elevate privileges by itself,
- does not install services, drivers, or persistence,
- makes no network connections,
- does not modify the processes or files it inspects.

Its "Restart as admin" action uses the standard Windows `runas` prompt and
requires explicit user consent.

Please note that the app is **not** a security verdict product. Findings such
as "unsigned", "running from temp", or "external connection" are deliberately
not treated as vulnerabilities or threats.

## Unblocking downloaded builds

Windows SmartScreen may warn about an unsigned community build. If you trust
the source, the included helper removes the download mark:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\unblock.ps1
```
