# Integration matrix (2026-12-16)

| Integration | Version / commit | Licence | Used for | How RePort calls it | State | Evidence |
|---|---|---|---|---|---|---|
| REA | rea-agents 7.1.0 (repo `156f97d6`) | MIT | static evidence + decompilation of own binaries | `report/rea.py` → REA CLI with portable Node 24.24.0, `--json`, allowlist: inspect-artifact, inspect-pe-imports, audit-release-exposure, decompile-all | VERIFIED | `tests/test_rea.py`, `tests/test_case_a.py` |
| REA decompiler provider | Ghidra 12.2 + Temurin JDK 25 | Apache-2.0 / GPL+CE | decompile-all for Case A reconstruction | `rea.decompile`; GHIDRA_INSTALL_DIR/JAVA_HOME set only for REA's process | VERIFIED | `CaseADecompile`, `rea doctor` all Ghidra checks healthy |
| ReversePort | 1.37.0 (`21981146`) | MIT | design reference (trace compare, visual diff) | none (Node/TS, no Roblox target) | evaluated, no code reuse | docs/UPSTREAM_RESEARCH.md |
| REA-Games | `6d39f4f0` | MIT | method: record / tape / verify, GAME.md | our trace spec in report.game.json follows the same idea | evaluated, method adopted | docs/UPSTREAM_RESEARCH.md |
| roblox-dev-kit | `5da82877` | MIT | Roblox mesh limits (20k tris), FBX axes | constants in blender_scripts/convert.py | evaluated (bash, Windows stubs) | docs/UPSTREAM_RESEARCH.md |
| Roblox Studio MCP (official) | StudioMCP.exe via %LOCALAPPDATA%\Roblox\mcp.bat | Roblox terms | run places, console, screenshots | `report/studio_mcp.py` (stdio JSON-RPC); `.mcp.json` Roblox_Studio | PARTIAL: server reachable, 0 tools until enabled in Studio | `report integrations` |
| Rojo | 7.8.0 | MPL-2.0 | Game.rbxl, sourcemap | `studio.build`, `studio.typecheck` | VERIFIED | Pipeline tests |
| Luau CLI + luau-analyze | 0.750 | MIT | run port traces, Luau unit tests, strict check | equivalence, LuauRuntimeSuite | VERIFIED | tests |
| luau-lsp + Roblox defs | 1.71.0, defs @ `af698a24` | MIT | Roblox-aware type check | `studio.typecheck` | VERIFIED | `test_roblox_typecheck_catches_errors` |
| clang (llvm-mingw) | 20261215 / clang 23.1.8 | Apache-2.0 + LLVM exc. | C reference builds, own EXE | h_test, exe_case | VERIFIED | tests |
| Blender | 5.2.6 LTS | GPL-2.0+ | model conversion | `report/blender.py` headless | VERIFIED (6 model cases) | `tests/test_blender.py` |
| Node (portable) | 24.24.0 | MIT | runtime for REA | tools/node, not on PATH | VERIFIED | `REAIntegration.test_version_pinned` |
| Claude Code plugin | 2.1.348 CLI | — | distribution of agents/skills/hooks/MCP | `.claude-plugin/plugin.json` + `marketplace.json` | VERIFIED | validate + real install |
| Pillow | 12.1.1 | MIT-CMU | sprite slicing | assets.slice_sheet | VERIFIED | `Assets.*` |
| Lune, StyLua, Selene, Wally, TestEZ | — | — | not needed yet (own luau test runner; luau-lsp covers checks) | — | NOT_STARTED | |
