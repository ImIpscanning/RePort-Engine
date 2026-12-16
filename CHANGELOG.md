# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/). Pre-1.0 releases may break anything.

## [Unreleased]

## [0.1.0-alpha.1] - 2026-12-16

First development pre-release. **Not stable.** Nothing has been verified inside Roblox Studio yet.

### Added
- Pipeline with checkpoints and resume: validate → inspect → import → transform → assets → build → test → export (`report pipeline`).
- C subset → versioned IR → Luau compiler with explicit C integer semantics.
- Luau runtimes: common (14 modules) + 2D, 2.5D and 3D, selected automatically from `report.game.json`.
- Trace-based equivalence engine with five verdicts and mutation tests. Own executables can be used as the oracle (`oracle_exe`, needs `exe-oracle` in the manifest).
- REA 7.1.0 integration: allowlisted static analyses, plus `decompile-all` through Ghidra 12.2 with JDK 25. Evidence is checked by SHA-256.
- Case A example: own EXE → Ghidra pseudocode → clean-room reconstruction (by a separate agent that did not see the source) → Luau, demonstrated against the EXE.
- Headless Blender 5.2.6 conversion to FBX + .blend, verified by re-import (size, hierarchy, bones, animation, collision naming).
- Rojo build, `Game.rbxl`/`.rbxlx`, and a Roblox-aware type check (luau-lsp 1.71.0 + Roblox definitions).
- Official Roblox Studio MCP client. Tools that upload or publish are refused.
- Adapter registry, detector (engines including CryEngine; PE/ELF/NES/GB/GBA headers) and compatibility matrix.
- Portable installer: `tools.lock.json` with pinned versions and SHA-256, `scripts/setup.ps1`/`setup.sh`, `report setup`, `scripts/doctor.py` and `scripts/update-tools.py`. The tools folder is configurable (`REPORT_TOOLS_DIR`, `report.local.json`).
- Claude Code plugin and self-hosted marketplace: 27 agents, 32 skills, SessionStart hook, Studio MCP server, `bin/report` launcher.
- New commands: `dashboard` (static HTML), `capabilities`, `integrations`, `agents`, `compatibility`, `diagnostics`, `verify` and `audit`, plus the scripts `benchmark.py` and `prepublish_audit.py`.
- MIT licence, third-party notices, attributions, security policy, contributing guide, code of conduct, GitHub CI and release workflows, issue and PR templates.

### Fixed
- Test A: the gem was unreachable.
- The glTF importer's bone-shape helper was exported as a mesh.
- `GameConfig.luau` was invalid for nested config objects.
- The REA environment inherited a stale `GHIDRA_INSTALL_DIR` and an old `JAVA_HOME`.
- The tools in the shared `bin/` were detected as one another.
- The pre-publication check missed binaries because the header check never fired.

### Verified integrations (Windows 10 x64, Python 3.14)
Rojo 7.8.0, Luau 0.750, luau-lsp 1.71.0, clang 23.1.8 (llvm-mingw), Blender 5.2.6, Node 24.24.0, REA 7.1.0, Ghidra 12.2, Temurin JDK 25.0.5, and Claude Code 2.1.348 (plugin validate and install).

### Test results
- Python: 55 tests. Luau runtime: 55 tests. All pass.
- Clean clone with every tool installed by `setup.ps1 -Optional` and a minimal PATH: all suites pass.
- Equivalence demonstrated: 2D 397 frames, 2.5D 346 frames, 3D 920 frames, Case A 30,000 random frames against the EXE.

### Known limitations
- Not executed in Roblox Studio (needs the user to enable the Studio MCP server).
- No homebrew ROM case.
- Linux and macOS not tested.
- CI never run on GitHub.
- Only the C subset is transformed.
- Audio is not converted.
- The wheel needs a repository checkout.
- The gravity-cap mutation in Case A is an equivalent mutant: it is unreachable in that level.

### Dependencies
See `tools.lock.json` and THIRD_PARTY_NOTICES.md. Python dependency: Pillow (optional, sprites).
