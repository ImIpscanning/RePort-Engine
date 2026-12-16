# Requirement matrix (MASTER_SPEC + MASTER_IMPLEMENTATION_V2)

Statuses (V2 §20): VERIFIED · IMPLEMENTED_NOT_VERIFIED · PARTIAL · BLOCKED · UNSUPPORTED · NOT_STARTED.
VERIFIED = an automated test or recorded command ran and passed on 2026-12-16 (Windows 10 IoT LTSC, Python 3.14.5).
Suites: `tests/test_report.py`, `tests/test_tooling.py`, `tests/test_case_a.py`, `tests/test_blender.py`, `tests/test_rea.py` (57 total), `tests/luau/run.luau` (55). Run all: `python -m report verify`.
Agents: owner names refer to `.claude/agents/` (see docs/AGENT_REGISTRY.md).

| ID | Requirement | Deps | Owner | Status | Evidence | Blocker |
|---|---|---|---|---|---|---|
| REQ-01 | Spec, CLAUDE.md, tracking docs | — | documentation-agent | VERIFIED | files in repo; `report audit` checks references | |
| REQ-02 | Authorization manifest; refuse unauthorized/DRM | — | security-compliance-agent | VERIFIED | `Manifest.*`, `Pipeline.test_init_rejects_unauthorized` | |
| REQ-03 | Inputs are data, never executed | REQ-02 | security-compliance-agent | IMPLEMENTED_NOT_VERIFIED | `h_import` copies only; REA/Blender run fixed allowlisted commands; no test proves absence of execution | |
| REQ-04 | Upstream research (REA, ReversePort, REA-Games, dev-kit, Studio MCP, tools) | — | dependency-researcher | VERIFIED | `docs/UPSTREAM_RESEARCH.md` (commits, licences, interfaces read 2026-12-16) | |
| REQ-05 | Claude Code config: agents, skills, hooks, settings, .mcp.json | — | master-architect | VERIFIED | `.claude/` (27 agents, 32 skills, PostToolUse test hook in the clone; SessionStart hook in the plugin); `.mcp.json` = official Roblox_Studio server | |
| REQ-06 | Agents usable for real work | REQ-05 | master-architect | PARTIAL | dependency-researcher, runtime-architect, reconstruction-agent (clean-room Case A) and the claude-code-guide researcher did real work; the others are untested |  |
| REQ-08 | Environment doctor / capabilities | — | environment-agent | VERIFIED | `report doctor`, `report capabilities` | |
| REQ-09 | Reproducible pinned dependencies in tools/ | — | environment-agent | VERIFIED | `tools.lock.json` + `report setup`; clean clone installed all 12 tools via `setup.ps1 -Optional` and passed the suite with a minimal PATH; `Tooling.*` tests (sha256 mismatch, zip slip) |  |
| REQ-10 | Checkpoints, structured log, retries, resume | — | master-architect | VERIFIED | `Recovery.test_resume`, `Pipeline.test_full` | |
| REQ-11 | Cache, queue, cancellation, budgets, temp cleanup | REQ-10 | performance-agent | PARTIAL | byte/file budgets, per-tool timeouts, download cache in tools/_downloads, REA decompile resume; no result cache between projects, no concurrency setting |  |
| REQ-12 | Extensible adapter registry with declared capabilities | — | game-format-agent | VERIFIED | `report/registry.py`; `report compatibility`; `report audit` checks cited tests exist | |
| REQ-13 | Detector: engines incl. CryEngine, binaries, ROMs, architecture | REQ-12 | game-format-agent | VERIFIED | `Detector.test_engines_and_limits`, `Detector.test_binary_headers` (real clang-built PE) | |
| REQ-14 | REA integration via real interfaces, provenance | REQ-04 | rea-integration-agent | VERIFIED | `REAIntegration.*` (static evidence), `CaseADecompile.test_ghidra_decompiles_own_exe` (Ghidra 12.2 via REA, evidence sha256-checked) |  |
| REQ-15 | ReversePort evaluated / integrated where compatible | REQ-04 | reverseport-engineer | PARTIAL | evaluated; pinned reference checkout (`report setup reverseport`); no code reused, design reference for lag/visual diff |  |
| REQ-16 | REA-Games evaluated / integrated | REQ-04 | rea-games-engineer | PARTIAL | evaluated; pinned reference checkout; trace/oracle method in use; GAME.md specs not written yet |  |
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
| REQ-39 | Case A own EXE end to end | REQ-14 | rea-integration-agent | VERIFIED | `CaseAOracle.*`: reconstruction demonstrated vs the EXE on 10×3000 random frames, mutations detected, oracle refused without `exe-oracle`; pipeline `examples/exe_case` demonstrated (397 frames) | Studio run pending (B-04) |
| REQ-40 | Case B homebrew ROM end to end | REQ-14 | rea-integration-agent | NOT_STARTED | ROM headers detected (`Detector.test_binary_headers`); no ROM project yet | |
| REQ-41 | Recovery / resume | REQ-10 | qa-agent | VERIFIED | `Recovery.test_resume` | |
| REQ-42 | Unified CLI incl. capabilities, integrations, agents, compatibility, diagnostics, verify, audit, pipeline | — | master-architect | VERIFIED | commands run 2026-12-16; `RuntimesAndPipeline` uses `pipeline` | |
| REQ-43 | Iterative correction loop | REQ-33 | qa-agent | PARTIAL | retry budget in `run_phases`; findings fixed this session listed in PROGRESS.md; no automatic agent dispatch | |
| REQ-44 | Dashboard | REQ-42 | documentation-agent | VERIFIED | `report dashboard` (static HTML), `Dashboard.test_render_escapes_and_counts` |  |
| REQ-45 | Performance measurements on low-end hardware | — | performance-agent | VERIFIED | `scripts/benchmark.py` → docs/PERFORMANCE.json: ~1.3 s and <1 MiB Python peak per example on a 12-thread PC | subprocess memory and Studio frame time not measured |
| REQ-46 | Licence review | REQ-04 | security-compliance-agent | PARTIAL | THIRD_PARTY_NOTICES.md + ATTRIBUTIONS.md cover every tool; no third-party code vendored; MIT chosen; Roblox API-dump terms not reviewed by a lawyer |  |
| REQ-47 | Independent final audit | all | qa-agent | NOT_STARTED | `report audit` exists (static checks) | |
| REQ-48 | Portability: no personal paths, configurable tools dir, OS detection, per-platform diagnostics | — | environment-agent | VERIFIED | `Tooling.test_tools_dir_is_configurable`, `Tooling.test_plugin_install_keeps_tools_per_user`, `PrepublishAudit.*`; `report doctor` hints | Linux/macOS untested |
| REQ-49 | Installers setup.ps1 / setup.sh / doctor / update-tools | REQ-48 | environment-agent | PARTIAL | setup.ps1 clean install verified on Windows; `scripts/doctor.py`, `scripts/update-tools.py` run | setup.sh not executed (no Linux/macOS here) |
| REQ-50 | Claude Code plugin (agents, skills, hooks, MCP, launcher) | REQ-05 | master-architect | VERIFIED | `claude plugin validate .` passed; real install from local marketplace: 32 skills, 27 agents, 1 hook, 1 MCP server; hook + `bin/report` run from the installed copy | |
| REQ-51 | Licences and community files (MIT, notices, attributions, security, contributing, CoC) | REQ-46 | security-compliance-agent | VERIFIED | files present; `scripts/prepublish_audit.py` requires them | |
| REQ-52 | Repository protection (.gitignore before git, no secrets/ROMs/binaries/personal paths) | — | security-compliance-agent | VERIFIED | `scripts/prepublish_audit.py` (0 findings), `PrepublishAudit.test_detects_planted_problems` | |
| REQ-53 | README (en) + README.es.md with verified vs pending | — | documentation-agent | VERIFIED | `README.md`, `README.es.md` | |
| REQ-54 | GitHub Actions CI (tests, Luau, static, equivalence, schemas, docs, secrets, packages, release) | — | qa-agent | IMPLEMENTED_NOT_VERIFIED | `.github/workflows/ci.yml`, `release.yml` written | never run: no remote repository (needs user authorization) |
| REQ-55 | Distribution: wheel, portable ZIP, plugin, source; PyPI evaluated | REQ-54 | master-architect | PARTIAL | wheel built locally (`pip wheel .`); release workflow builds sdist/wheel/ZIP; PyPI deferred (wheel needs the repo runtime) | |
| REQ-56 | SemVer, CHANGELOG, first pre-release 0.1.0-alpha.1 | — | documentation-agent | VERIFIED | `CHANGELOG.md`, plugin.json 0.1.0-alpha.1, pyproject 0.1.0a1 | not tagged/published |
| REQ-57 | Git: main branch, organized commits, templates, labels | REQ-52 | master-architect | VERIFIED | local repo on `main`, topic commits; `.github/ISSUE_TEMPLATE`, PR template, `.github/labels.yml` | no remote (by instruction) |
