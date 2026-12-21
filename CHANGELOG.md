# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/). Pre-1.0 releases may break anything.

## [Unreleased]

## [1.0.0] - 2026-12-20
First stable release, **scoped to games written within RePort's documented subsets** (DECISIONS D-V1-03). Unity and
Unreal adapters remain EXPERIMENTAL (B-14). Known limitations: docs/V1_KNOWN_LIMITATIONS.md; scope and open items:
docs/V1_RELEASE_READINESS.md.
### Changed
- Version 1.0.0 (package and plugin); classifier Production/Stable.
- `scripts/acceptance.py` exits 1 on failing cells; every Studio screenshot must match its recorded SHA-256.
### Added
- Studio records carry `screenshot_sha256` and an attestation note.
- External projects: tictactoe.lua (MIT) converted unmodified and played in Studio; 2048.c, free-python-games snake and the official Godot `2d/pong` demo rejected with located diagnostics (docs/V1_EXTERNAL_PROJECTS.md).
- EN/ES guides (docs/GUIDE.md, docs/GUIDE.es.md); V1 audit, readiness, limitations, benchmarks and restart-leak docs.
### Fixed
- Trace harnesses: boolean getters recorded as 1/0 on every side; the Lua reference reads the trace's input width (was fixed at 3).
- GDScript: a rejected `var` initializer no longer reports every later use of the name.

## [1.0.0-rc.2] - 2026-12-20
Release candidate prepared on main: not tagged, not released. Unity and Unreal adapters stay EXPERIMENTAL (B-14).
### Changed
- Version 1.0.0rc2 (package) / 1.0.0-rc.2 (plugin).
- Tool states MANAGED/EXTERNAL_VERIFIED/VERSION_MISMATCH/MISSING/CORRUPTED/UNVERIFIED; `report tools --adopt`.
- The wheel ships runtime/, tools.lock.json and locks/; outside a clone caches and tools go to ~/.report-engine.
- `scripts/benchmark.py`: cold/warm runs with median, p95, min, max (docs/V1_BENCHMARKS.md); the dashboard reads the new format.
- Release workflow: SHA256SUMS; only SemVer pre-releases are marked prerelease; refuses to overwrite an existing release.
### Added
- 18-criterion functional acceptance matrix (`scripts/acceptance.py`): all 14 matrix cases at 18/18 (docs/ACCEPTANCE_TESTS.md).
- Studio playtests of all 19 examples on the current runtime, with restart where the game has one (`scripts/studio_record.py`; black/uniform screenshots are rejected).
- Restart leak check in Studio: 50 restarts, instance counts flat (docs/V1_RESTART_LEAK.md).
- `compiler.subset_scan`: every out-of-subset C construct with its line and an alternative, in transform_report.json.
- External open-source projects run (docs/V1_EXTERNAL_PROJECTS.md): both outside the subsets, reported as UNSUPPORTED with located diagnostics.
- docs/V1_LIMITATIONS_REPORT.md generated from the Studio records; `scripts/test_summary.py` for CI counts.
### Fixed
- Unity 2D/3D hosts kept objects of the old module after R: collected gems stayed hidden after a restart. Found on screen in Studio.
- Runtime: Physics3D resting-contact edge teleport, GameLoop dt validation and backlog clamp, Renderer3D re-add leak, UI fade callback, destroy()/clear() for restart, callback error isolation in Timers/Events, gamepad input, overlapping one-shot audio, narrow-viewport 2D slice, HUD safe insets.
- Generated places keep the chat window hidden during load (legacy chat re-enabled itself).

## [1.0.0-rc.1] - 2026-12-19
Release candidate prepared on main: not tagged, not released. Unity and Unreal adapters are EXPERIMENTAL (B-14).
See docs/RELEASE_CANDIDATE.md.
### Changed
- Version 1.0.0rc1 (package) / 1.0.0-rc.1 (plugin).
- Unity/Unreal reference traces build only the reference source (no second Roslyn/cppfront pass): unity_2d test phase 2.26 s → 1.24 s, unreal_project 0.65 s → 0.29 s (docs/PERFORMANCE.json).
- Wheel ships report/js_ast.js and report/roslyn/CsDump.cs; release workflow smoke-tests the installed wheel.
- `entry` must stay inside input/; the C reference reports compile/run failures instead of a JSON error.
### Added
- Unreal host draws coins (read-only `host_getters` in report.game.json); Unity hosts take colours from the project's own sprites/materials (`unity.looks`).
- R restart in Unity, Unreal and Godot hosts (fresh copy of the generated module); verified in Studio on unity_2d and unreal_project.
- Dashboard: Studio playability (experimental flag, host, restart) and pipeline performance sections.
### Fixed
- `runtime/2d/Renderer2D.luau` treated a boolean `false` from `isSolid` as solid: C#, JS, TS and Godot 2D hosts drew every tile. Found by the Studio screen playtests.
- Godot 3D host read the row-major `.tscn` basis as column-major (mirrored rotations, camera facing the sky).
- Hosted places hide the default chat window, which covered the HUD.
- Tests that need Pillow or GBDK skip instead of erroring on a clean install.
### Added
- Audio Engine (`report/audio.py`, docs/AUDIO.md): ffmpeg OGG conversion with probe verification and Roblox limits; status stays `converted-locally`.
- Unity 2D/3D and Unreal hosts (render, camera, HUD, controls); Studio screen+keyboard playtests with screenshots for 9 cases.
- V5 spec (`docs/MASTER_IMPLEMENTATION_V5.md`).
- Universal IR v3 (`report/uir.py`): code/gameplay/scene/assets/behavior layers, JSON Schemas, validation, migration from C IR 0.2.
- Python → Luau frontend (`report/pyfront.py`, CPython `ast`) and Lua → Luau frontend (`report/luafront.py`, own parser), sharing the dyn-1 emitter (`report/luau_dyn.py`); wired into `report pipeline` and `report playtest`.
- Original example games `examples/python_game` and `examples/lua_game` with evidence suites, mutations and coverage (`scripts/dyn_evidence.py`), and Studio playtests.
- `report setup lua`: Lua 5.4.9 built from the pinned lua.org source (installer support for pinned C source builds).
- Frontend API (`report/frontends.py`): one registry for source-language frontends used by `report transform` and `report test`.
- Universal Retro Adapter SDK and Game Boy adapter (`report/retro.py`): header + checksum, GBDK symbols, 2bpp tiles,
  palette, tilemaps → Asset/Scene IR; the homebrew ROM run headless in Mesen2 as the comparison reference.
- `runtime/2d/TileScreen.luau`: tile + sprite compositor (DMG rules) for retro 2D hosts.
- `examples/gb_homebrew` "Lantern Hop": original Game Boy homebrew built with GBDK-2020, ported natively (logic, graphics,
  host), with logic, visual, mutation and coverage evidence (`scripts/gb_evidence.py`) and a Studio playtest.
- Pinned tools: TypeScript 5.9.3 (npm), GBDK-2020 4.6.0, Mesen2 2.1.1 (comparison only).
- C++ frontend (`report/cppfront.py`, clang JSON AST), C# frontend (`report/csfront.py`, Roslyn syntax dump built with the
  .NET SDK), JavaScript and TypeScript frontends (`report/jsfront.py` + `report/js_ast.js`); all lower to UIR dyn-1 and are
  registered in `report/frontends.py`. Original examples `examples/cpp_game`, `cs_game`, `js_game`, `ts_game` with evidence
  scripts (`scripts/cpp_evidence.py`, `cs_evidence.py`, `js_evidence.py`) and subsets in `docs/subsets/` (TypeScript page
  includes the roblox-ts evaluation).
- NES adapter (iNES header, GBDK NES symbols, CHR tiles, palettes, attributes) and SNES adapter (LoROM header, WLA .sym,
  4bpp tiles, CGRAM, tilemaps) in `report/retro.py`; `TileScreen.composePal` (NES attribute palettes) and
  `TileScreen.composeLayers` (SNES BG layers + CGRAM indices).
- `examples/nes_homebrew` "Ember Run" (GBDK-2020 mos6502:nes) and `examples/snes_homebrew` "Orb Warden" (PVSnesLib,
  make-free `build.py`): original homebrew ported natively and compared with the ROMs in Mesen2 (logic, visual, mutations,
  coverage) by `scripts/gb_evidence.py`, which now handles gb/nes/snes.
- Pinned tools: .NET SDK 10.0.405, PVSnesLib 4.8.0, Godot 4.8-stable.
- Unity project adapter (`report/unity.py`: Unity YAML, .meta GUIDs, prefabs, 2D/3D decision, MonoBehaviour subset via the
  C# frontend) and Unreal project adapter (`report/unreal.py`: .uproject, ini input, UCLASS stripping, C++ gameplay via the
  C++ frontend; .uasset/.umap reported not-converted). `report pipeline` routes a report.game.json with `"engine"` through
  them. Hand-written examples `examples/unity_2d`, `unity_3d`, `unreal_project`; `scripts/engine_evidence.py`.
- GDScript frontend (`report/gdfront.py`, own parser) and Godot project adapter (`report/godot.py`: .tscn/.tres, 2D/3D);
  reference = the original project in Godot 4.8 headless. Original examples `examples/godot_2d`, `godot_3d`; `scripts/gd_evidence.py`.
- `scripts/acceptance.py`: the V5 §26 acceptance matrix built from artifacts on disk.
### Fixed
- SNES header titles kept their NUL padding.
- `report playtest` lost frames on long traces: Studio's console keeps only recent lines, and missing chunks were packed
  together so later frames were misaligned. Frames now accumulate across polls, the probe paces its output, and a gap
  makes the run insufficient evidence instead of being compacted.
- npm installs run `npm ci` inside the destination folder (`--prefix` mis-read some lockfiles).
- Trace harnesses (C, Luau, Studio probe) accept any number of inputs per step (was fixed at 3).
### Changed
- `.lua` files are now transformed by the Lua frontend instead of being copied with diagnostics.
- V4 spec (`docs/MASTER_IMPLEMENTATION_V4.md`).
- `report scan`, and export now writes inventory, coverage, unresolved components, dependency map, game profile, compatibility, fidelity, divergence and playability reports.
- SNES header and checksum detection (`.sfc`/`.smc`), tested with an original fixture.
- First real Roblox Studio playtests through the official MCP, recorded in `examples/*/studio-playtest.json`.
- `report playtest`: runs the trace inside Roblox Studio (Play mode) and compares it with the reference, using only allowlisted MCP tools.
- `examples/exe_tiles`: full chain on a stripped EXE with logic and graphics (reconstruction, validation, Luau, PNG assets, EditableImage host, Studio).
- `scripts/case_evidence.py`: several input suites, separate reconstruction/translation validation, mutations and coverage, recorded per case.
- C subset: global one-dimensional arrays and hex literals (IR 0.2.0).
- `report snes-tiles`: uncompressed SNES 2/4/8bpp tiles and BGR555 palettes to PNG.
### Changed
- `insufficient-evidence` results say `blocking: false` and what is missing; a missing oracle permission or EXE no longer stops build and export.
- Trace specs may name the step function (`trace.step`).
- Licence and provenance fields in `report.manifest.json` are optional metadata; a missing manifest no longer blocks local work. Execution permissions are still explicit.
- The Studio MCP allowlist uses the names the live server exposes.
### Fixed
- Python 3.11: backslash inside an f-string in `scripts/gen_claude_config.py`.
- A detector test assumed the host compiler emits PE on every OS.
- Windows CI installed only llvm-mingw.
- The inventory marked functions of untraced C files VERIFIED when they shared names with the traced file.
- The C trace harness overflowed the Windows stack on 100 000 inputs.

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
- Independent pre-release audit findings:
  - Two Blender skills were git-ignored by an overly broad pattern.
  - The C reference was compiled and run from `input/` without authorization; it now needs `reference-build` in the manifest.
  - The Studio MCP client used a blocklist; it now uses an allowlist, and the upload/cloud tools are denied to agents in `.claude/settings.json`.
  - REA ran through `cmd.exe`, which allowed injection through file names; it now runs `node` directly.
  - REA's npm tree was unpinned; it is now installed with `npm ci` from a lockfile.
  - The registry and docs disagreed on the REA and Studio MCP statuses.
  - The `oracle_exe` path could leave the source folder.
  - Tar extraction could write through a symlink chain.
  - Blender now runs with `--disable-autoexec`.
  - The version string disagreed with the plugin version.
  - The hook required `python`; it now falls back to `python3` first.
  - `examples/exe_case` had no README.
  - The limits of the clean-room claim are now documented.
- `setup` regenerated the Claude config with CRLF, which dirtied a fresh clone.

### Verified integrations (Windows 10 x64, Python 3.14)
Rojo 7.8.0, Luau 0.750, luau-lsp 1.71.0, clang 23.1.8 (llvm-mingw), Blender 5.2.6, Node 24.24.0, REA 7.1.0, Ghidra 12.2, Temurin JDK 25.0.5, and Claude Code 2.1.348 (plugin validate and install).

### Test results
- Python: 57 tests. Luau runtime: 55 tests. All pass.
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
