# Releasing

This checklist is for maintainers. Nothing here pushes or publishes
automatically.

## 1. Prepare

1. Update the version in `p2p/__init__.py` (`__version__`).
2. Update `CHANGELOG.md` with the new version section and date.
3. Update the version in `build.ps1`'s output zip name and in `p2p.spec` if
   needed.
4. Confirm all links use `https://github.com/abdelk4dir0x/port2process` in
   README, CONTRIBUTING, pyproject, and CHANGELOG.
5. Run the full checks:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\run_ui_tests.ps1
```

Expected: all tests pass and the headless smoke exits 0.

## 2. Build

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Output: `dist\port2process-v1.0.0.zip`.

Verify the packaged executable:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\dist\port2process\port2process.exe --smoke
Write-Output $LASTEXITCODE   # must be 0
```

Also launch it normally once on a real Windows desktop and check that the
splash, Open ports page, and navigation work.

## 3. Publish on GitHub

1. Commit and push to `main`.
2. Create a tag: `git tag v1.0.0` and `git push origin v1.0.0`.
3. Create a GitHub Release from the tag.
4. Attach `dist\port2process-v1.0.0.zip`.
5. Paste the relevant `CHANGELOG.md` section as the release body.
6. Keep "Set as a pre-release" unchecked for stable versions.

The `release.yml` workflow can build and attach the artifact when a `v*`
tag is pushed; use it or attach the zip manually.

## 4. After release

- Confirm the release zip downloads and unblocks with `tools\unblock.ps1`.
- Update README badge counts and documentation if behavior changed.
- Close related issues with a short note referencing the version.

## Versioning

The project follows [Semantic Versioning](https://semver.org/):
`MAJOR.MINOR.PATCH`.

- **MAJOR** — incompatible changes to data format or UI behavior.
- **MINOR** — new pages, features, or data sources.
- **PATCH** — bug fixes and performance improvements.

## Repository settings to configure on GitHub

- Description: use the suggested text in README → "Repository metadata".
- Topics: use the suggested list in README.
- Enable Issues and the issue forms in `.github/ISSUE_TEMPLATE/`.
- Enable "Private vulnerability reporting" under Security.
- Set the default branch to `main`.
- Protect `main` with the CI check from `.github/workflows/ci.yml`.
