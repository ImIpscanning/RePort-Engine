# Requirement matrix (MASTER_SPEC + MASTER_IMPLEMENTATION_V2)

Statuses (V2 §20): VERIFIED · IMPLEMENTED_NOT_VERIFIED · PARTIAL · BLOCKED · UNSUPPORTED · NOT_STARTED.
VERIFIED = an automated test or recorded command ran and passed on 2026-12-16 (Windows 10 IoT LTSC, Python 3.14.5).
Suites: `tests/test_report.py` (28), `tests/test_blender.py` (8), `tests/test_rea.py` (5), `tests/luau/run.luau` (55). Run all: `python -m report verify`.
Agents: owner names refer to `.claude/agents/` (see docs/AGENT_REGISTRY.md).

| ID | Requirement | Deps | Owner | Status | Evidence | Blocker |
|---|---|---|---|---|---|---|
| REQ-01 | Spec, CLAUDE.md, tracking docs | — | documentation-agent | VERIFIED | files in repo; `report audit` checks references | |
| REQ-02 | Authorization manifest; refuse unauthorized/DRM | — | security-compliance-agent | VERIFIED | `Manifest.*`, `Pipeline.test_init_rejects_unauthorized` | |
| REQ-03 | Inputs are data, never executed | REQ-02 | security-compliance-agent | IMPLEMENTED_NOT_VERIFIED | `h_import` copies only; REA/Blender run fixed allowlisted commands; no test proves absence of execution | |
| REQ-04 | Upstream research (REA, ReversePort, REA-Games, dev-kit, Studio MCP, tools) | — | dependency-researcher | VERIFIED | `docs/UPSTREAM_RESEARCH.md` (commits, licences, interfaces read 2026-12-16) | |
| REQ-05 | Claude Code config: agents, skills, hooks, settings, .mcp.json | — | master-architect | VERIFIED | `.claude/` (27 agents, 30 skills, PostToolUse test hook); `.mcp.json` = official Roblox_Studio server | |
| REQ-06 | Agents usable for real work | REQ-05 | master-architect | PARTIAL | dependency-researcher and runtime-architect produced the research and runtime in this session; the other 25 not yet exercised | |
| REQ-08 | Environment doctor / capabilities | — | environment-agent | VERIFIED | `report doctor`, `report capabilities` | |
| REQ-09 | Reproducible pinned dependencies in tools/ | — | environment-agent | VERIFIED | `docs/DEPENDENCIES.md` (versions + sha256, pinned in `tools.lock.json`, installed by `report setup`, no PATH change) |  |
| REQ-10 | Checkpoints, structured log, retries, resume | — | master-architect | VERIFIED | `Recovery.test_resume`, `Pipeline.test_full` | |
| REQ-11 | Cache, queue, cancellation, budgets, temp cleanup | REQ-10 | performance-agent | PARTIAL | byte/file budgets, per-tool timeouts, Blender one process per model; no result cache, no concurrency setting | |
| REQ-12 | Extensible adapter registry with declared capabilities | — | game-format-agent | VERIFIED | `report/registry.py`; `report compatibility`; `report audit` checks cited tests exist | |
| REQ-13 | Detector: engines incl. CryEngine, binaries, ROMs, architecture | REQ-12 | game-format-agent | VERIFIED | `Detector.test_engines_and_limits`, `Detector.test_binary_headers` (real clang-built PE) | |
| REQ-14 | REA integration via real interfaces, provenance | REQ-04 | rea-integration-agent | PARTIAL | `REAIntegration.*` (5 tests, REA 7.1.0): 3 static evidence types on own EXE, sha256 provenance, pipeline inspect | decompilation needs Ghidra ≥12.2 + JDK ≥25 (B-07) |
| REQ-15 | ReversePort evaluated / integrated where compatible | REQ-04 | reverseport-engineer | PARTIAL | evaluated: no Roblox target, Node/TS; design reuse planned (trace tolerances already in equivalence) | no code integrated |
| REQ-16 | REA-Games evaluated / integrated | REQ-04 | rea-games-engineer | PARTIAL | evaluated: record/tape/verify matches our trace equivalence; GAME.md not yet written per example | |
| REQ-17 | Versioned, validated IR | — | ir-architect | PARTIAL | function-level IR `Compiler.test_ir_valid`, `test_ir_version_check`; entities/scenes not in IR | |
| REQ-18 | C → Luau semantic transformer | REQ-17 | compiler-architect | VERIFIED | `Compiler.*`, `LanguageEquivalence.test_mathlib` (20 cases), 3 games demonstrated | |
| REQ-19 | Lua → Luau | REQ-17 | compiler-architect | PARTIAL | copy + diagnostics `Compiler.test_lua_diagnostics` | |
| REQ-20 | C++, C#, JS, TS, Python frontends | REQ-17 | compiler-architect | UNSUPPORTED | registry marks them unsupported | needs tree-sitter/clang frontends |
| REQ-21 | Strict Luau + Roblox type validation | — | roblox-builder | VERIFIED | `LuauTypeCheck.test_strict`, `RuntimesAndPipeline.test_roblox_typecheck_catches_errors` (0 diagnostics on all 3 places; planted error detected) | |
| REQ-22 | Common runtime modules (14) | — | runtime-architect | PARTIAL | 12 pure modules: `LuauRuntimeSuite` (55 Luau tests); Audio, UI, Input binding: type-checked only | not run in Studio (B-04) |
| REQ-23 | 2D runtime | REQ-22 | runtime-architect | IMPLEMENTED_NOT_VERIFIED | logic demonstrated (397 frames); Renderer2D/host type-checked; Collision2D/Tilemap/Parallax unit-tested | B-04 |
| REQ-24 | 2.5D runtime | REQ-22 | hybrid-runtime-engineer | IMPLEMENTED_NOT_VERIFIED | lanes game demonstrated (346 frames); Plane25D unit-tested; Renderer25D type-checked | B-04 |
| REQ-25 | 3D runtime | REQ-22 | runtime3d-engineer | IMPLEMENTED_NOT_VERIFIED | Test B demonstrated (920 frames); Coords/Physics3D unit-tested; Renderer3D/Camera3D type-checked | B-04 |
| REQ-26 | Automatic runtime selection, 2D never upgraded | REQ-13 | runtime-architect | VERIFIED | `RuntimesAndPipeline.test_all_dimensionalities` | |
| REQ-27 | Asset pipeline (ids, hashes, dedupe, licence, authorization) | — | asset-engineer | VERIFIED | `Assets.test_sheet_and_dedupe` | |
| REQ-28 | Blender automation: 6 mandatory model cases | — | blender-agent | VERIFIED | `BlenderPipeline.*` (8 tests, Blender 5.2.6 LTS, round-trip verified, mutation detected) | |
| REQ-29 | Blender case 7: real import into Studio | REQ-28, B-04 | roblox-studio-agent | BLOCKED | FBX produced; Studio import not done | B-04 |
| REQ-30 | Official Studio MCP connected and used | — | roblox-studio-agent | PARTIAL | `report integrations`: official server `RobloxStudio 1.0.0` reached over stdio; 0 tools / 0 studios | B-04 |
| REQ-31 | Runtimes executed inside Studio | REQ-30 | roblox-studio-agent | BLOCKED | — | B-04 |
| REQ-32 | Rojo project, Game.rbxl, Game.rbxlx | — | roblox-builder | VERIFIED | `Pipeline.test_full`, `RuntimesAndPipeline.test_all_dimensionalities`; rbxl by Rojo 7.8.0 | |
| REQ-33 | Logical equivalence engine + verdicts + mutation | — | equivalence-agent | VERIFIED | `Equivalence.test_verdicts`; gravity mutation → incompatible | |
| REQ-34 | Fidelity: temporal/physical per-field reporting | REQ-33 | equivalence-agent | PARTIAL | per-field max error + first mismatch; positions/velocity-derived state compared; no timer/animation fields yet | |
| REQ-35 | Visual fidelity (image comparison) | REQ-31 | equivalence-agent | NOT_STARTED | needs Studio screen_capture | B-04 |
| REQ-36 | Test A 2D | — | qa-agent | PARTIAL | 397 frames demonstrated; not played in Studio | B-04 |
| REQ-37 | Test B 3D | — | qa-agent | PARTIAL | 920 frames demonstrated (jumps, steps, coins, wall, respawn); not played in Studio | B-04 |
| REQ-38 | 2.5D test | — | qa-agent | PARTIAL | 346 frames demonstrated (lanes, cooldown, wall, pit); not played in Studio | B-04 |
| REQ-39 | Case A own EXE end to end | REQ-14 | rea-integration-agent | PARTIAL | own EXE built (examples/exe_case), REA static evidence recorded; reconstruction from decompiled code not done | B-07 |
| REQ-40 | Case B homebrew ROM end to end | REQ-14 | rea-integration-agent | NOT_STARTED | ROM headers detected (`Detector.test_binary_headers`); no ROM project yet | |
| REQ-41 | Recovery / resume | REQ-10 | qa-agent | VERIFIED | `Recovery.test_resume` | |
| REQ-42 | Unified CLI incl. capabilities, integrations, agents, compatibility, diagnostics, verify, audit, pipeline | — | master-architect | VERIFIED | commands run 2026-12-16; `RuntimesAndPipeline` uses `pipeline` | |
| REQ-43 | Iterative correction loop | REQ-33 | qa-agent | PARTIAL | retry budget in `run_phases`; findings fixed this session listed in PROGRESS.md; no automatic agent dispatch | |
| REQ-44 | Dashboard | REQ-42 | documentation-agent | NOT_STARTED | | |
| REQ-45 | Performance measurements on low-end hardware | — | performance-agent | NOT_STARTED | | |
| REQ-46 | Licence review | REQ-04 | security-compliance-agent | PARTIAL | licences recorded for every installed tool; REA THIRD_PARTY_NOTICES and Roblox API-dump terms not reviewed | |
| REQ-47 | Independent final audit | all | qa-agent | NOT_STARTED | `report audit` exists (static checks) | |
