# Independent version cycle

| Version | Planned scope |
|---|---|
| 0.1.0 | Foundation: GUI, X-Plane discovery, read-only environment and database inventory |
| 0.2.0 | EHSI installation, runtime management, reversible Lua bridge deployment |
| 0.3.0 | Unified OpenAIP, Natural Earth and Sonny database management |
| 0.4.0 | Regional terrain data packages |
| 0.5.0 | API onboarding, secure credential storage, connection validation |
| 0.6.0 | Updates, data integrity checks and repair |
| 0.7.0 | Diagnostics and compatibility management |
| 0.9.0 | Clean-machine testing |
| 1.0.0 | Production release |

## v0.1.0 limits

Foundation is read-only discovery and inventory. No downloads, no changes to simulator files, no credential collection, no automatic installation. Detect multiple X-Plane roots, including non-default drive letters and custom paths; never assume the development machine's drives exist. Show missing, unverified and available components separately.

The reference database is one logical source in Hybrid mode, with provenance, coverage, version, validation and licence recorded per constituent. Native mode excludes external providers. Do not ship any provider dataset until its redistribution conditions are established.

The instrument baseline is v0.8.0 (commit 3001f31fd1ff7929a492eed200664104f082385c in the separate instrument repository). App, bridge, manager, data packages and documentation have independent version records. No unsolicited instrument modifications. All later deployment actions require explicit selection and reversible backups.

Release evidence must distinguish static/fixture tests, Windows clean-machine validation, and actual X-Plane simulator tests.
