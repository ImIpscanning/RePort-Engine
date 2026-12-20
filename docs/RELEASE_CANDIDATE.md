# 1.0.0-rc.1 — release candidate (prepared on main, not tagged, not released)

Package `1.0.0rc1`, plugin `1.0.0-rc.1`, CHANGELOG section `[1.0.0-rc.1]`. Tagging `v1.0.0-rc.1` would run
`release.yml` and create a **draft pre-release**; the stable `1.0.0` is not published automatically.

## Gate (2026-12-19)
| Check | Result |
|---|---|
| Full suite, maintainer machine with all toolchains | 160 tests OK |
| Clean clone + `pip install -e .` (no extras, no toolchains) | 159 tests OK, 81 skipped (before the last additions) |
| Wheel contents | includes report/js_ast.js, report/roslyn/CsDump.cs; release.yml installs the wheel and checks them |
| `report verify`, `report audit`, `scripts/prepublish_audit.py` | ok / ok / OK |
| Acceptance matrix (`scripts/acceptance.py`) | 14/14 cases PASS (12/12 artifacts each) |
| GitHub Actions | 9/9 jobs green on 4e388d1, 2b5cabb and c7c6fd1; see the run for the rc commit |
| Independent audit (subagent, read-only) | 7 findings, all fixed in this candidate (below) |

## Independent audit: findings and fixes
| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | high | wheel missed js_ast.js and roslyn/CsDump.cs | package-data + wheel smoke test in release.yml |
| 2 | high | version still 0.1.0a1, no rc CHANGELOG section | bumped everywhere, `[1.0.0-rc.1]` section |
| 3 | high | Unity/Unreal not labelled experimental | `experimental: True` in registry, EXPERIMENTAL in matrix, README, dashboard |
| 4 | medium | matrix said "no host / host not played" after the Studio host runs | rows updated with evidence paths |
| 5 | medium | `entry` path not contained in input/ | `is_relative_to(input)` check like retro_rom/oracle_exe |
| 6 | medium | C reference: no compile timeout, crash became JSONDecodeError | timeout, returncode and parse errors reported |
| 7 | low | CI silently skips Mesen/ffmpeg/rojo/luau-lsp/Studio tests | documented as local-only in docs/ACCEPTANCE_TESTS.md |

Not covered by the audit: line-by-line review of the Luau runtime and of the five source frontends.

## Real capabilities (what is demonstrated)
| Capability | Status | Evidence |
|---|---|---|
| C subset → Luau (2D, 2.5D, 3D) | verified | equivalence traces; Studio playtests |
| Python, Lua, C++, C#, JavaScript, TypeScript → Luau | verified for the documented subsets | 8–9 suites each vs the real interpreter/compiler; Studio traces 370–752 frames, 0 mismatches; hosts played on screen |
| GDScript, Godot 2D/3D projects | partial | reference = Godot 4.8 headless; 7/7 and 5/6 mutants; hosts played; 3D has no HUD |
| Game Boy / NES / SNES (own homebrew with source) | verified for these ROMs | Mesen2 logic + visual + mutation + coverage; hosts played |
| Unity 2D/3D projects | **experimental** | reference = RePort's UnityEngine stand-in on .NET, not Unity; host colours from own sprites/materials; R restart verified on unity_2d |
| Unreal projects (C++ gameplay) | **experimental** | reference = clang++ against RePort's stub, not Unreal; coins drawn; R restart verified by instance data |
| Universal IR v3 | verified | `uir.validate == []` on every case; JSON Schemas |
| Assets: sprites, dedupe, Blender models/rigs | partial | re-import checks; rigs not imported into Studio |
| Audio (ffmpeg → OGG) | partial | real conversions in tests; never uploaded; no loudness normalisation |
| Studio playability | partial | 19 examples PLAYABLE_WITH_LIMITATIONS; restart shown on 2 engine cases + retro; dashboard lists each |
| Performance | measured | docs/PERFORMANCE.json (pipeline 1.7–6.5 s per example, Python peak ≤ 15 MiB); in-Studio frame time not measured |
| Commercial games / ROMs | out of scope | detection only; never converted, never committed |

## What is still missing before a stable 1.0.0
1. **B-14 (external):** Unity Editor and Unreal Engine need the user's accounts and licence acceptance. Until their Play-mode traces are compared, both adapters stay experimental.
2. **Studio rendering in the second 2026-12-19 session:** the Studio viewport rendered black (sky included) while the game ran, so the coin/colour changes were checked through live instance data and the HUD, not visually. Re-capture screenshots when the Studio window renders again.
3. Restart not exercised in Studio for unity_3d, godot_2d, godot_3d (same mechanism, unverified there); Game Over → restart flows of cpp/js/ts not reached on screen.
4. Assets are shown as colours: no image/mesh/audio is imported into Roblox, because uploads need explicit user approval and an asset id.
5. Local-only evidence (Mesen, ffmpeg, rojo, luau-lsp, Godot, Studio) is not re-run by CI.
6. No line-by-line audit of the Luau runtime and frontends; no in-Studio frame-time profiling.
7. The wheel is for the CLI only: `runtime/`, examples and tools.lock.json live in a clone (README "Distribution").
8. Maintainer decision: tag `v1.0.0-rc.1`, collect feedback, then decide on `1.0.0`.
