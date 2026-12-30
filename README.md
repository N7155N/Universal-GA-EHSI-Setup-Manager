# Universal GA EHSI Setup & Data Manager

Independent Windows setup, configuration and unified database management companion for Universal GA EHSI on X-Plane 12.

**Status:** v0.1.0 Foundation Edition — planned, not yet released.

## Scope

- Detect X-Plane installations and existing EHSI components, including multiple installations.
- Inventory local geography, aeronautical and terrain data as one logical reference database, retaining individual source provenance.
- Support the existing Native and Hybrid allocation without silently introducing external sources in Native mode.
- In later versions, manage installation, dependencies, terrain packages, API credentials, software updates, diagnostics and rollback.

The instrument is independently maintained and frozen at [v0.8.0](https://github.com/N7155N/Universal-EHSI---Lua-X-plane-12.x/tree/v0.8.0-community-beta1). Its read-only simulator architecture, telemetry bridge, ports and display are protected; this repository does not modify them.

See [roadmap and development boundaries](docs/ROADMAP.md).

## Licensing and safety

Manager source: MIT (see LICENSE). Third-party data and runtime components retain their own terms. No API credentials, proprietary navigation data, downloaded datasets or runtime binaries are committed. Simulator use only. No actual clean-machine or simulator validation has yet been performed for this manager.
