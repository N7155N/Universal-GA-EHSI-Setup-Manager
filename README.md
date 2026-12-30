# Universal GA EHSI Setup & Data Manager
**v0.1.0 — Foundation Edition** | independent Windows utility, MIT

Read-only discovery and inventory for the frozen Universal GA EHSI v0.8.0 instrument. No installation, updates, downloads, API calls, credential collection, simulator writes, or changes to the instrument's selected data mode.

## Run on Windows
1. Extract the ZIP into a new folder. Requires Python 3.10+ with Tkinter (Python 3.12 recommended).
2. Double-click **Start_Setup_Manager.cmd**. No admin rights required.
3. Choose **Native** or **Hybrid**, then **Scan system**. Native is the default: no external database or external runtime inspections.
4. Use **Add X-Plane location**, **Add EHSI folder**, or the Hybrid Reference database tab to identify non-standard paths. The manager reads the existing mode preference but never changes it.
5. Select any evidence row to see its path and evidence. Export JSON/CSV to a new private filename if desired. Reports contain local paths; redact before sharing.

Example headless inventory (PowerShell or Command Prompt, from the extracted folder):
```powershell
py -3 Setup_Manager.py --scan --mode hybrid --xplane-root "H:\X-Plane 12 LAB" --ehsi-root "K:\Downloads\Universal_GA_EHSI_v0.8.0" --report "inventory.json"
```
Optional `--openaip`, `--geodata`, `--gpkg`, `--terrain` accept exact file paths. Inputs are inventory candidates only; they are not applied to EHSI. Native ignores external overrides.

## Discovery & evidence
- X-Plane local installation record, Steam libraries including VDF paths, fixed Windows drives and conventional folders, plus manual paths. Bounded directory scan, not a full disk crawl. Excludes network/removable drive auto-scans.
- Native airport and radio/fix/airway file presence, scenery list, FlyWithLua folder / exact bridge, possible duplicate telemetry scripts; no navdata content copied or interpreted.
- EHSI manifests and declared version; frozen 0.8.0 main-source hash checked against its local manifest. Not authenticated and not a full installation integrity check. Optional desktop, terrain and OPERA runtime executable evidence; no subprocess execution or live port tests.
- One logical reference database: OpenAIP counts by category/country, Natural Earth indexed/geopackage alternatives, Sonny tile bounds and missing raster/pyramid references (up to 5,000 tile rows). No terrain raster geometry, coverage completeness or vertical datum certification. Provider attribution and licensing remain separate.
- SQLite immutable read-only connections, no WAL/SHM creation. Active nonempty WAL/journal causes inspection to be withheld. Metadata queries have a bounded execution budget; close any importer before scanning.
- SCHEMA OK means selected checks passed, not a whole-database integrity or simulator compatibility guarantee. MISSING means no candidate at checked locations; REVIEW and UNVERIFIED require follow-up. File existence never guarantees live operation.
- OPERA and NOAA SIGMET are real-world sources, not simulator weather. No remote connections in this foundation.

## Build executable on Windows
Source distribution is ready; no Windows EXE included in this ZIP because the build host is Linux. Install Python 3.12 including Tk, then use:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Build-Windows.ps1
```
This creates a local build venv, installs pinned PyInstaller, runs tests and builds the executable into `dist`. The launcher uses the executable if present, otherwise Python. Build requires internet; runtime inventory does not.

## Scope and support
[Development roadmap](docs/ROADMAP.md) • [Acceptance checklist](docs/WINDOWS_ACCEPTANCE.md) • [Tests](TEST_RESULTS.md).
Instrument baseline: [v0.8.0](https://github.com/N7155N/Universal-EHSI---Lua-X-plane-12.x/tree/v0.8.0-community-beta1). Simulator only. No third-party dataset included; licence eligibility has not been established by an inventory result. MIT applies to manager source, not provider data.
